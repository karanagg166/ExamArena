import { School } from "@/types/school";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
  Mail,
  Phone,
  MapPin,
  Building2,
  Globe,
  Calendar,
  Hash,
  UserCheck,
} from "lucide-react";
import { formatDateIST } from "@/lib/date";

export default function SchoolProfileCard({ school }: { school: School }) {
  return (
    <div className="w-full max-w-4xl mx-auto space-y-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <Card className="overflow-hidden border-none shadow-xl bg-gradient-to-br from-indigo-50 to-white dark:from-slate-900 dark:to-slate-950">
        <div className="h-32 bg-indigo-600/10 dark:bg-indigo-600/20 w-full" />
        <CardContent className="relative px-8 pb-8 pt-0">
          <div className="-mt-16 mb-4 relative z-10 flex flex-col md:flex-row items-center md:items-end gap-6">
            <div className="w-32 h-32 rounded-2xl bg-card p-2 shadow-lg flex-shrink-0 border border-indigo-500/30">
              <div className="w-full h-full bg-info-soft rounded-xl flex items-center justify-center text-primary">
                <Building2 size={48} className="opacity-50" />
              </div>
            </div>
            <div className="flex-1 text-center md:text-left mb-2">
              <h1 className="text-3xl font-extrabold text-foreground tracking-tight">
                {school.name}
              </h1>
              <p className="text-primary font-medium flex items-center justify-center md:justify-start gap-2 mt-1">
                <Hash size={16} />
                School Code: {school.schoolCode} •{" "}
                {school.type.charAt(0) + school.type.slice(1).toLowerCase()}
              </p>
            </div>
            {school.type && (
              <div className="mb-2">
                <Badge className="px-3 py-1 bg-info-soft text-primary hover:bg-indigo-200 border-none transition-colors">
                  {school.type.charAt(0) + school.type.slice(1).toLowerCase()}{" "}
                  School
                </Badge>
              </div>
            )}
          </div>

          <div className="grid md:grid-cols-2 gap-8 mt-8 border-t border-border pt-8">
            <div className="space-y-4">
              <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wider">
                Contact Information
              </h3>
              <div className="space-y-3">
                {school.email && (
                  <div className="flex items-center gap-3 text-foreground">
                    <div className="w-8 h-8 rounded-full bg-muted flex items-center justify-center text-muted-foreground">
                      <Mail size={16} />
                    </div>
                    <span>{school.email}</span>
                  </div>
                )}
                {school.phoneNo && (
                  <div className="flex items-center gap-3 text-foreground">
                    <div className="w-8 h-8 rounded-full bg-muted flex items-center justify-center text-muted-foreground">
                      <Phone size={16} />
                    </div>
                    <span>{school.phoneNo}</span>
                  </div>
                )}
                {school.website && (
                  <div className="flex items-center gap-3 text-foreground">
                    <div className="w-8 h-8 rounded-full bg-muted flex items-center justify-center text-muted-foreground">
                      <Globe size={16} />
                    </div>
                    <a
                      href={school.website}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-primary hover:underline"
                    >
                      {school.website.replace(/^https?:\/\//, "")}
                    </a>
                  </div>
                )}
                <div className="flex items-start gap-3 text-foreground">
                  <div className="w-8 h-8 rounded-full bg-muted flex items-center justify-center text-muted-foreground mt-1">
                    <MapPin size={16} />
                  </div>
                  <span className="mt-1">
                    {[
                      school.address,
                      school.city,
                      school.state,
                      school.country,
                      school.pincode,
                    ]
                      .filter(Boolean)
                      .join(", ") || "No address provided"}
                  </span>
                </div>
              </div>
            </div>

            <div className="space-y-6">
              <div className="space-y-4">
                <h3 className="text-sm font-semibold flex items-center gap-2 text-muted-foreground uppercase tracking-wider">
                  <UserCheck size={16} />
                  Administration
                </h3>
                <div className="bg-muted p-4 rounded-xl border border-border relative">
                  <p className="text-sm text-muted-foreground mb-1">
                    Principal
                  </p>
                  <p className="font-semibold text-foreground">
                    {school.principalName || "Not assigned"}
                  </p>
                </div>
              </div>

              <div className="space-y-4 border-t border-border pt-6">
                <h3 className="text-sm font-semibold flex items-center gap-2 text-muted-foreground uppercase tracking-wider">
                  <Calendar size={16} />
                  System Information
                </h3>
                <div className="flex items-center gap-2 text-muted-foreground text-sm">
                  <span>Registered:</span>
                  <span className="font-medium text-foreground">
                    {formatDateIST(school.createdAt)}
                  </span>
                </div>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
