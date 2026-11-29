import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: ["/", "/login", "/signup", "/forgot-password"],
      disallow: ["/api/", "/student/", "/teacher/", "/principal/", "/admin/", "/profile/"],
    },
  };
}
