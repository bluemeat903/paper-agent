'use client';

import { usePathname } from 'next/navigation';
import { ReactNode, useEffect, useState } from 'react';

interface PageTransitionProps {
  children: ReactNode;
}

export default function PageTransition({ children }: PageTransitionProps) {
  const pathname = usePathname();
  const [displayChildren, setDisplayChildren] = useState(children);
  const [transitionStage, setTransitionStage] = useState<'fade-in' | 'fade-out'>('fade-in');

  useEffect(() => {
    // When pathname changes, trigger fade-out
    setTransitionStage('fade-out');

    const timeout = setTimeout(() => {
      // Update content and fade-in
      setDisplayChildren(children);
      setTransitionStage('fade-in');
    }, 200);

    return () => clearTimeout(timeout);
  }, [pathname, children]);

  return (
    <div
      className={`page-transition ${
        transitionStage === 'fade-in' ? 'animate-page-enter' : 'animate-page-exit'
      }`}
    >
      {displayChildren}
    </div>
  );
}
