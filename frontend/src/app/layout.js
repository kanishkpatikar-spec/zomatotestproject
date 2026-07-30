import './globals.css';

export const metadata = {
  title: 'ZomatoAI — AI-Powered Restaurant Recommendations',
  description: 'Find your perfect meal with AI-powered restaurant recommendations tailored to your preferences.',
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <head>
        <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=swap" />
        <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Playfair+Display:wght@600;700&display=swap" />
      </head>
      <body>
        {children}
      </body>
    </html>
  );
}
