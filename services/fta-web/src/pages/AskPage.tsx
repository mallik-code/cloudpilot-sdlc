import { Alert, Button, Card, Group, List, Stack, Text, Textarea, Title } from '@mantine/core';
import { useState, type FormEvent } from 'react';

import { useAsk } from '@/api/hooks';
import { PageTitle } from '@/components/PageTitle';
import { ErrorState } from '@/components/states';
import { askSchema } from '@/lib/schemas';
import { t } from '@/strings/en';

/** S6: rules Q&A with numbered, clickable citations (UI-14). */
export function AskPage() {
  const ask = useAsk();
  const [question, setQuestion] = useState('');
  const [error, setError] = useState<string | null>(null);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const parsed = askSchema.safeParse({ question });
    if (!parsed.success) {
      setError(parsed.error.issues[0]?.message ?? 'Check the question');
      return;
    }
    setError(null);
    ask.mutate(parsed.data.question);
  };

  const answer = ask.data;
  return (
    <Stack maw={760}>
      <PageTitle>{t.ask.title}</PageTitle>
      <Text>{t.ask.intro}</Text>
      <form onSubmit={submit} noValidate>
        <Stack gap="sm">
          <Textarea
            label={t.ask.question}
            description={t.ask.questionHint}
            autosize
            minRows={2}
            value={question}
            onChange={(event) => {
              setQuestion(event.currentTarget.value);
            }}
            error={error}
          />
          <Group>
            <Button type="submit" loading={ask.isPending} aria-busy={ask.isPending}>
              {ask.isPending ? t.ask.asking : t.ask.submit}
            </Button>
          </Group>
        </Stack>
      </form>
      {ask.isError && <ErrorState error={ask.error} />}
      <div role="status" aria-live="polite">
        {answer && !answer.is_found && (
          <Alert color="gray" variant="light" role="note">
            {t.ask.notFound}
          </Alert>
        )}
      </div>
      {answer?.is_found && (
        <Card withBorder component="section" aria-labelledby="answer-title">
          <Title order={2} size="h4" id="answer-title" mb="xs">
            Answer
          </Title>
          <Text>
            {answer.answer}{' '}
            {answer.citations.map((citation) => (
              <a key={citation.passage_id} href={`#source-${citation.number}`} aria-label={`Source ${citation.number}`}>
                [{citation.number}]
              </a>
            ))}
          </Text>
          <Title order={3} size="h5" mt="md" mb="xs">
            {t.ask.sources}
          </Title>
          <List type="ordered" spacing="sm">
            {answer.citations.map((citation) => (
              <List.Item key={citation.passage_id} id={`source-${citation.number}`}>
                <Text fw={500} size="sm">
                  {citation.title}
                </Text>
                <Text size="xs" c="dimmed">
                  {citation.citation}
                </Text>
                <Text size="sm">{citation.text}</Text>
              </List.Item>
            ))}
          </List>
          <Text size="xs" c="dimmed" mt="sm">
            {t.aiLabel}
          </Text>
        </Card>
      )}
    </Stack>
  );
}
