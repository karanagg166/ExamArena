import {
  Award,
  BarChart3,
  BookOpen,
  Building2,
  ClipboardList,
  GraduationCap,
  Plus,
  School,
  Search,
  UserCheck,
  UserCircle,
  Users,
  type LucideIcon,
} from "lucide-react";

export type HomeRole = "STUDENT" | "TEACHER" | "PRINCIPAL" | "ADMIN";

export interface HomeLink {
  title: string;
  description: string;
  href: string;
  icon: LucideIcon;
}

export interface HomeSection {
  title: string;
  links: HomeLink[];
}

export interface HomeContext {
  hasSchool: boolean;
  hasStudentProfile: boolean;
}

export interface HomeNotice {
  title: string;
  body: string;
  action: { label: string; href: string };
}

export interface HomePlan {
  roleLabel: string;
  intro: string;
  actions: { label: string; href: string; icon?: LucideIcon; primary?: boolean }[];
  notice?: HomeNotice;
  sections: HomeSection[];
}

/** What each role's home page offers. Plain words, real destinations. */
export function homePlan(role: HomeRole, ctx: HomeContext): HomePlan {
  switch (role) {
    case "STUDENT":
      return {
        roleLabel: "Student",
        intro: "Your exams, results and class in one place.",
        actions: [
          { label: "My exams", href: "/student/exams", icon: ClipboardList, primary: true },
          { label: "Find an exam", href: "/exams", icon: Search },
        ],
        notice: ctx.hasStudentProfile
          ? undefined
          : {
              title: "Join your class",
              body: "Enter the 8-character join code your teacher gave you. Exams set for your class appear here once your teacher accepts you.",
              action: { label: "Enter join code", href: "/student/profile" },
            },
        sections: [
          {
            title: "Exams",
            links: [
              { title: "My exams", description: "Exams set for you, in progress and finished.", href: "/student/exams", icon: ClipboardList },
              { title: "Results", description: "Marks and answer keys your teachers have released.", href: "/student/exams?tab=results", icon: Award },
              { title: "Find an exam", description: "Search by name or exam code, including password-protected ones.", href: "/exams", icon: Search },
              { title: "Progress", description: "How your scores have moved across exams.", href: "/student/analytics", icon: BarChart3 },
            ],
          },
          {
            title: "School",
            links: [
              { title: "My class", description: "Your section, class teacher and join code.", href: "/student/class", icon: GraduationCap },
              { title: "Classmates", description: "Students enrolled at your school.", href: "/students", icon: Users },
              { title: "My school", description: "Principal, address and contact details.", href: "/student/school", icon: School },
              { title: "Profile", description: "Your details and your parents’ contacts.", href: "/student/profile", icon: UserCircle },
            ],
          },
        ],
      };
    case "TEACHER":
      return {
        roleLabel: "Teacher",
        intro: "Build papers, run exams and mark them.",
        actions: [
          { label: "New exam", href: "/teacher/exams/create", icon: Plus, primary: true },
          { label: "Join requests", href: "/teacher/requests?tab=students", icon: UserCheck },
        ],
        notice: ctx.hasSchool
          ? undefined
          : {
              title: "Join your school to reach your classes",
              body: "You can draft exams now. To publish them to classes and see your students, ask to join your school and wait for the principal to approve you.",
              action: { label: "Join a school", href: "/teacher/school/join" },
            },
        sections: [
          {
            title: "Exams",
            links: [
              { title: "My exams", description: "Drafts, published papers and their questions.", href: "/teacher/exams", icon: ClipboardList },
              { title: "New exam", description: "Sections, timing, marks and negative marking.", href: "/teacher/exams/create", icon: Plus },
              { title: "Results and marking", description: "Mark written answers, then release results.", href: "/teacher/exams?tab=results", icon: Award },
              { title: "Analytics", description: "Averages, pass rates and who needs help.", href: "/teacher/analytics", icon: BarChart3 },
            ],
          },
          {
            title: "Classes and people",
            links: [
              { title: "Join requests", description: "Students waiting to join your classes.", href: "/teacher/requests?tab=students", icon: UserCheck },
              { title: "My classes", description: "Rosters and the join code for each class.", href: "/teacher/classes", icon: GraduationCap },
              { title: "Students", description: "Look up a student and their exam record.", href: "/students", icon: Users },
              ctx.hasSchool
                ? { title: "School", description: "Your school’s details and staff.", href: "/teacher/school", icon: Building2 }
                : { title: "Join a school", description: "Request to join, or check your request.", href: "/teacher/school/join", icon: School },
              { title: "Profile", description: "Subjects, qualifications and contact details.", href: "/teacher/profile", icon: UserCircle },
            ],
          },
        ],
      };
    case "PRINCIPAL":
      return {
        roleLabel: "Principal",
        intro: "Approvals, classes and results across your school.",
        actions: [
          { label: "Review approvals", href: "/principal/teacher-requests", icon: UserCheck, primary: true },
          { label: "Classes", href: "/principal/school/classes", icon: GraduationCap },
        ],
        sections: [
          {
            title: "Running the school",
            links: [
              { title: "Teacher approvals", description: "Teachers who asked to join your school.", href: "/principal/teacher-requests?tab=faculty", icon: UserCheck },
              { title: "Student requests", description: "Students waiting for a class place.", href: "/principal/teacher-requests?tab=students", icon: GraduationCap },
              { title: "Classes", description: "Create classes, assign teachers, share join codes.", href: "/principal/school/classes", icon: GraduationCap },
              { title: "School profile", description: "Address, contacts and school code.", href: "/principal/school", icon: Building2 },
            ],
          },
          {
            title: "Exams and people",
            links: [
              { title: "Exams", description: "Every exam set in your school.", href: "/teacher/exams", icon: ClipboardList },
              { title: "Results", description: "Leaderboards and marking progress by exam.", href: "/teacher/exams?tab=results", icon: Award },
              { title: "Students", description: "Rosters and individual records.", href: "/students", icon: Users },
              { title: "Teachers", description: "Staff, departments and subjects.", href: "/teachers", icon: BookOpen },
            ],
          },
        ],
      };
    default:
      return {
        roleLabel: "Administrator",
        intro: "Schools, staff and students on the platform.",
        actions: [{ label: "Schools", href: "/schools", icon: School, primary: true }],
        sections: [
          {
            title: "Directory",
            links: [
              { title: "Schools", description: "Registered schools and their codes.", href: "/schools", icon: School },
              { title: "Teachers", description: "Every teacher account.", href: "/teachers", icon: BookOpen },
              { title: "Students", description: "Every student account.", href: "/students", icon: Users },
              { title: "All exams", description: "Exams across all schools.", href: "/exams", icon: Search },
              { title: "Profile", description: "Your account details.", href: "/profile", icon: UserCircle },
            ],
          },
        ],
      };
  }
}
