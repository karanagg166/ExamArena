import { StudentProfileResponse } from "@/types/student";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Mail, Phone, MapPin, Calendar, User, Hash, Users } from "lucide-react";

import { formatDateIST } from "@/lib/date";

export default function StudentProfileCard({
  student,
}: {
  student: StudentProfileResponse;
}) {
  const { user } = student;

  const formatDate = (ds: string) => {
    if (!ds) return "N/A";
    const res = formatDateIST(ds);
    return res === "—" ? "Invalid date" : res;
  };

  return (
    <div className="w-full max-w-4xl mx-auto space-y-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <Card className="overflow-hidden border-none shadow-xl bg-gradient-to-br from-emerald-50 to-white dark:from-slate-900 dark:to-slate-950">
        <div className="h-32 bg-emerald-600/10 dark:bg-emerald-600/20 w-full" />
        <CardContent className="relative px-8 pb-8 pt-0">
          <div className="-mt-16 mb-4 relative z-10 flex flex-col md:flex-row items-center md:items-end gap-6">
            <div className="w-32 h-32 rounded-2xl bg-card p-2 shadow-lg flex-shrink-0 border border-emerald-500/30">
              <div className="w-full h-full bg-success-soft rounded-xl flex items-center justify-center text-success">
                <User size={48} className="opacity-50" />
              </div>
            </div>
            <div className="flex-1 text-center md:text-left mb-2">
              <h1 className="text-3xl font-extrabold text-foreground tracking-tight">
                {user.name}
              </h1>
              <p className="text-success font-medium flex items-center justify-center md:justify-start gap-2 mt-1">
                <Hash size={16} />
                Roll No: {student.rollNo}
                {student.className ? ` • Class: ${student.className}` : ""} •
                Admitted {formatDate(student.dateOfAdmission)}
              </p>
            </div>
            <div className="mb-2 hidden md:block">
              <Badge className="px-4 py-2 text-sm bg-success-soft text-success hover:bg-emerald-200 border-none shadow-sm">
                Student
              </Badge>
            </div>
          </div>

          <div className="grid md:grid-cols-2 gap-8 mt-8 border-t border-border pt-8">
            <div className="space-y-4">
              <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wider">
                Personal Information
              </h3>
              <div className="space-y-3">
                <div className="flex items-center gap-3 text-foreground">
                  <div className="w-8 h-8 rounded-full bg-muted flex items-center justify-center text-muted-foreground">
                    <Calendar size={16} />
                  </div>
                  <span>Date of Birth: {formatDate(student.dob)}</span>
                </div>
                <div className="flex items-center gap-3 text-foreground">
                  <div className="w-8 h-8 rounded-full bg-muted flex items-center justify-center text-muted-foreground">
                    <Mail size={16} />
                  </div>
                  <span>{user.email}</span>
                </div>
                <div className="flex items-center gap-3 text-foreground">
                  <div className="w-8 h-8 rounded-full bg-muted flex items-center justify-center text-muted-foreground">
                    <Phone size={16} />
                  </div>
                  <span>{user.phoneNo}</span>
                </div>
                <div className="flex items-start gap-3 text-foreground mt-2">
                  <div className="w-8 h-8 rounded-full bg-muted flex items-center justify-center text-muted-foreground flex-shrink-0 mt-1">
                    <MapPin size={16} />
                  </div>
                  <span className="mt-1 leading-relaxed">
                    {[user.city, user.state, user.country, user.pincode]
                      .filter(Boolean)
                      .join(", ") || "No address provided"}
                  </span>
                </div>
              </div>
            </div>

            <div className="space-y-4">
              <h3 className="text-sm font-semibold flex items-center gap-2 text-muted-foreground uppercase tracking-wider">
                <Users size={16} />
                Parent & Guardian Details
              </h3>
              <div className="space-y-3">
                {student.fatherName && (
                  <div className="p-3.5 rounded-xl bg-muted border border-border space-y-1.5">
                    <span className="text-xs font-semibold text-success">👨 Father</span>
                    <div className="flex items-center justify-between text-sm">
                      <span className="text-muted-foreground">Name</span>
                      <span className="font-medium text-foreground">{student.fatherName}</span>
                    </div>
                    {student.fatherEmail && (
                      <div className="flex items-center justify-between text-sm">
                        <span className="text-muted-foreground">Email</span>
                        <a href={`mailto:${student.fatherEmail}`} className="font-medium text-success hover:underline">{student.fatherEmail}</a>
                      </div>
                    )}
                    {student.fatherPhoneNo && (
                      <div className="flex items-center justify-between text-sm">
                        <span className="text-muted-foreground">Phone</span>
                        <span className="font-medium text-foreground">{student.fatherPhoneNo}</span>
                      </div>
                    )}
                  </div>
                )}

                {student.motherName && (
                  <div className="p-3.5 rounded-xl bg-muted border border-border space-y-1.5">
                    <span className="text-xs font-semibold text-success">👩 Mother</span>
                    <div className="flex items-center justify-between text-sm">
                      <span className="text-muted-foreground">Name</span>
                      <span className="font-medium text-foreground">{student.motherName}</span>
                    </div>
                    {student.motherEmail && (
                      <div className="flex items-center justify-between text-sm">
                        <span className="text-muted-foreground">Email</span>
                        <a href={`mailto:${student.motherEmail}`} className="font-medium text-success hover:underline">{student.motherEmail}</a>
                      </div>
                    )}
                    {student.motherPhoneNo && (
                      <div className="flex items-center justify-between text-sm">
                        <span className="text-muted-foreground">Phone</span>
                        <span className="font-medium text-foreground">{student.motherPhoneNo}</span>
                      </div>
                    )}
                  </div>
                )}

                {student.guardianName && (
                  <div className="p-3.5 rounded-xl bg-muted border border-border space-y-1.5">
                    <span className="text-xs font-semibold text-success">🛡️ Guardian ({student.guardianRelation || "Guardian"})</span>
                    <div className="flex items-center justify-between text-sm">
                      <span className="text-muted-foreground">Name</span>
                      <span className="font-medium text-foreground">{student.guardianName}</span>
                    </div>
                    {student.guardianEmail && (
                      <div className="flex items-center justify-between text-sm">
                        <span className="text-muted-foreground">Email</span>
                        <a href={`mailto:${student.guardianEmail}`} className="font-medium text-success hover:underline">{student.guardianEmail}</a>
                      </div>
                    )}
                    {student.guardianPhoneNo && (
                      <div className="flex items-center justify-between text-sm">
                        <span className="text-muted-foreground">Phone</span>
                        <span className="font-medium text-foreground">{student.guardianPhoneNo}</span>
                      </div>
                    )}
                  </div>
                )}

                {!student.fatherName && !student.motherName && !student.guardianName && (
                  <div className="p-4 rounded-xl bg-muted border border-border space-y-3">
                    {student.parentName && (
                      <div className="flex items-center justify-between">
                        <span className="text-sm text-muted-foreground">Parent Name</span>
                        <span className="font-medium text-foreground">{student.parentName}</span>
                      </div>
                    )}
                    {student.parentEmail && (
                      <div className="flex items-center justify-between">
                        <span className="text-sm text-muted-foreground">Parent Email</span>
                        <a href={`mailto:${student.parentEmail}`} className="font-medium text-success hover:underline">{student.parentEmail}</a>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
