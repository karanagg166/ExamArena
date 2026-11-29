# Authorization: casbin RBAC + in-process ReBAC

ExamArena answers two different questions, so it has two layers.

| Layer | Question | Data | Where |
|---|---|---|---|
| **RBAC (casbin)** | May this *role* perform this *action* at all? ("students start attempts", "teachers grade") | Static policy, no DB | `app/core/rbac.py`, `rbac_model.conf` |
| **ReBAC (Zanzibar-style)** | May this *user* act on this *object*? ("does this teacher manage *this* exam?") | Relations derived live from existing tables | `app/core/authz/` |

A request passes casbin first (cheap, no I/O, rejects the wrong role early with
the existing error messages), then the ReBAC check on the concrete resource.
Casbin stays because it is cheap and its policy is the one place that lists
role capabilities. ReBAC replaces the hand-written object checks that used to
live in five modules.

```mermaid
flowchart LR
    R[HTTP request] --> A[get_current_user<br/>JWT + blacklist]
    A --> C{casbin<br/>role, resource, action}
    C -- deny --> F1[403]
    C -- allow --> Z{ReBAC check<br/>object#permission@user}
    Z -- deny --> F2[403 / 404]
    Z -- allow --> H[handler]
    Z -. reads .-> P[(relation providers<br/>SQL views over Teacher, Student,<br/>SchoolClass, TeacherClass, Exam, ...)]
```

## The schema

`app/core/authz/examarena.zed` uses a SpiceDB-compatible subset: `definition`,
`relation` (with `type | type#rel` subjects), and `permission` with `+` union,
`&` intersection, `-` exclusion, `->` arrows, `nil` and parentheses. The same
file can be written to SpiceDB unchanged.

```
definition platform { relation admin: user  relation student: user }

definition school {
    relation platform: platform
    relation owner, appointed_principal, affiliated_admin,
             principal_teacher, faculty, staff, student, enrolled_student: user
    permission administer      = owner + appointed_principal + affiliated_admin
    permission manage          = platform->admin + owner + appointed_principal
    permission exam_admin      = principal_teacher
    permission material_reader = administer + faculty + enrolled_student
}
definition class {
    relation school: school
    relation homeroom_teacher, assigned_teacher, student: user
    permission staff_access    = school->administer + homeroom_teacher + assigned_teacher
    permission material_reader = staff_access + student
    permission review_join     = staff_access
}
definition exam {
    relation platform: platform
    relation owner: user
    relation school, published_school: school
    relation published_platform: platform
    permission manage        = platform->admin + owner + school->exam_admin
    permission grade         = manage
    permission view_metadata = manage + published_school->staff
                             + published_school->student + published_platform->student
}
definition attempt  { relation owner: user  relation exam: exam
                      permission manage = exam->manage  permission view = owner + manage }
definition answer   { relation attempt: attempt
                      permission grade = attempt->manage  permission view = attempt->view }
definition course_material { relation school, shared_in: school  relation class: class
    permission view = school->administer + class->material_reader + shared_in->material_reader }
definition join_request { relation platform: platform  relation requester: user  relation class: class
    permission decide = platform->admin + class->review_join  permission view = requester + decide }
```

(Condensed; the file has one relation per line plus the source of each.)

```mermaid
graph TD
    user((user)) -->|owner| exam
    user -->|principal_teacher| school
    exam -->|school| school
    exam -->|platform| platform
    user -->|admin| platform
    attempt -->|exam| exam
    user -->|owner| attempt
    answer -->|attempt| attempt
    class -->|school| school
    user -->|assigned_teacher / homeroom_teacher / student| class
    course_material -->|class| class
    course_material -->|school / shared_in| school
    join_request -->|class| class
```

## Relations come from existing tables (no drift)

There is no tuple table. Each `(type, relation)` is a `SqlRelation` in
`providers.py`: a `SELECT rid, sid` over the table that already owns the fact.
The engine filters it with `IN (...)` by resource ids (check, expand) or by
subject ids (lookup_resources). Changing `TeacherClass` changes the next
decision; nothing has to be kept in sync.

| Relation | Source |
|---|---|
| `platform#admin` / `#student` | `User.role` (+ a `Student` row) |
| `school#owner` | `School.createdBy`, role PRINCIPAL |
| `school#appointed_principal` | `Principal` row whose school equals the teacher's school; role PRINCIPAL; owns no school (encodes the legacy owner-first precedence) |
| `school#affiliated_admin` / `#principal_teacher` / `#faculty` / `#staff` | `Teacher.schoolId` with role ADMIN / PRINCIPAL / TEACHER / non-student |
| `school#student`, `#enrolled_student` | `Student.schoolId` (the second also requires the class to be in that school) |
| `class#homeroom_teacher` / `#assigned_teacher` | `SchoolClass.teacherId` / `TeacherClass`, same school, role TEACHER |
| `class#student` | `Student.classId`, class in the student's school |
| `exam#owner`, `#school`, `#published_school`, `#published_platform` | `Exam.teacherId → Teacher`, `Exam.isPublished` |
| `attempt#owner`, `#exam` | `StudentExam.studentId → Student.userId`, `StudentExam.examId` |
| `answer#attempt` | `StudentExamAnswer.studentExamId` |
| `course_material#*` | `CourseMaterial.schoolId / classId` |
| `join_request#*` | `ClassJoinRequest.studentUserId / classId` |

Attribute conditions (role, `isPublished`) are encoded in the view, the same
way SpiceDB deployments model them as relations that exist only while the
condition holds.

## Engine (`engine.py`)

* `check_bulk(type, ids, permission, subject)` is the core: it evaluates the
  expression over a *set* of ids, so one relation costs one query regardless
  of how many resources are checked (analytics uses this instead of a per-exam
  loop). `check` is `check_bulk` with one id.
* `lookup_resources` walks the expression in reverse (subject → resources),
  following arrows through `by_subjects`; intersections and exclusions are
  resolved by forward-checking the candidates.
* `lookup_subjects` and `expand` walk forward; `expand` returns the userset
  tree for debugging ("why can this user see this attempt?").
* **Request-scoped memoization**: one engine per DB session (`authorizer(session)`),
  caching decisions and fetched tuples. A SQLAlchemy `after_flush` /
  `after_commit` / rollback listener drops it, so a decision never outlives
  the data it was computed from.
* **Bounded depth** (16): cycles or pathological schemas raise
  `DepthExceeded`; `LocalBackend` turns every engine error into a deny and
  logs it (fail closed).

## Backends

`AUTHZ_BACKEND=local` (default) runs the engine in process. `AUTHZ_BACKEND=spicedb`
uses `SpiceDBBackend` (`spicedb.py`, optional dependency
`uv sync --extra spicedb`), which calls `CheckPermission`, `LookupResources`
and `LookupSubjects` on a SpiceDB cluster. `export_relationships()` streams
every derived tuple from the same SQL views for bootstrapping SpiceDB or for a
drift audit; until a continuous sync exists, SpiceDB answers can lag the
database, which is why it stays off by default.

## Migrated call sites

| Before | After |
|---|---|
| `exams/permissions.can_manage_exam(user, teacher, exam)` (sync) | `await can_manage_exam(user, exam, session?)` → `exam#manage` (16 call sites) |
| `exams/access.can_view_exam_metadata` | `exam#view_metadata` |
| `core/school_access.resolve_staff_access` | `lookup_resources(school#administer)`, else `school#faculty` + `class#staff_access` |
| `require_school_admin` | `school#manage` |
| `grading/permissions` | `exam#manage` on the request session |
| `attempts/router` (get, proctoring) | `attempt#view` (status codes unchanged: 404 for students, 403 for staff) |
| course materials (student scope) | `class#student` + `school#enrolled_student` |
| analytics per-exam loops | one `check_bulk(exam#manage)` per request |
| join requests | via `resolve_staff_access` (`class#review_join` defined for direct use) |

## Parity proof

`tests/authz/legacy_oracle.py` holds verbatim copies of the old rules.
`tests/authz/test_rebac_parity.py` builds a world with two schools, owner and
appointed principals, a principal with no authority, a principal whose
`Principal` row points at another school, admins with and without a school,
homeroom, assigned, idle and schoolless teachers, students in several classes,
a user with no profile, draft, published and orphan exams, attempts,
class/shared materials and join requests. It asserts that, for every
(user × resource × permission) in 8 permission families, the engine (bulk and
single check) equals the legacy decision, and that `lookup_resources` and
`lookup_subjects` agree with `check`. `test_rebac_engine.py` covers the DSL,
operator precedence, every operator, subject sets, memoization, one query per
relation in bulk checks, and deny-by-default (unknown permission, missing
provider, unknown resource or subject, cycles).

### Known intentional differences (invalid data only)

* A `STUDENT`-role user who still has a `Teacher` row is no longer treated as
  an exam owner (roles are exclusive; the old code trusted the stale row).
* A principal who *owns several schools* gets authority over all of them; the
  old code silently picked one at random.
* A student whose class belongs to a different school than `Student.schoolId`
  gets 403 instead of 404 from the materials scope (both deny).
