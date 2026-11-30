import { Title } from '@mantine/core';
import { useEffect, useRef } from 'react';

import { t } from '@/strings/en';

interface Props {
  children: string;
  /** Prefix the document title with "Error: " while a form shows errors. */
  hasErrors?: boolean;
}

/**
 * The page's single <h1>. On mount it sets the document title and moves focus
 * here, so keyboard and screen-reader users land at the start of new content.
 */
export function PageTitle({ children, hasErrors = false }: Props) {
  const ref = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    ref.current?.focus();
  }, [children]);

  useEffect(() => {
    document.title = `${hasErrors ? 'Error: ' : ''}${children} — ${t.appName}`;
  }, [children, hasErrors]);

  return (
    <Title order={1} ref={ref} tabIndex={-1} mb="md" style={{ outlineOffset: 4 }}>
      {children}
    </Title>
  );
}
