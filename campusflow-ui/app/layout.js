import "./globals.css";

export const metadata = {
  title: "CampusFlow - Student Agent Portal",
  description: "Autonomous AI Student Agent Portal powered by LangGraph",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
