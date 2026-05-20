import type { Metadata } from "next";
import { Inter, Cairo } from "next/font/google";
import { Providers } from "@/components/providers";
import "../globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-en",
});

const cairo = Cairo({
  subsets: ["arabic"],
  variable: "--font-ar",
});

export const metadata: Metadata = {
  title: "HR Collex | HRMS Dashboard",
  description:
    "Comprehensive Human Resource Management System — Employee Management, Attendance, Payroll & More",
};

import { NextIntlClientProvider } from "next-intl";
import { getMessages } from "next-intl/server";

export default async function RootLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: { locale: string };
}) {
  const { locale } = await params;
  const messages = await getMessages();
  const dir = locale === "ar" ? "rtl" : "ltr";

  return (
    <html lang={locale} dir={dir} className="dark" suppressHydrationWarning>
      <body className={`${inter.variable} ${cairo.variable} font-sans`}>
        <NextIntlClientProvider messages={messages}>
          <Providers>{children}</Providers>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
