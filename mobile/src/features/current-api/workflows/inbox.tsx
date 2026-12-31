import type { Notification } from "../generated/types.gen";
import { listAll, writeWorkflow } from "./data";
import { Badge, Body, Button, Card, Empty, Refresh, Section, Status, textDate, useAction, useWorkflowResource } from "./ui";

export function Inbox() {
  const inbox = useWorkflowResource("private-inbox", () => listAll<Notification>("/me/notifications"));
  const action = useAction(inbox.refresh);
  const unread = inbox.data?.filter(n => n.read_at === null).length ?? 0;
  return <Section title="Notifications" description={`${unread} unread · Your private inbox`} action={<Refresh onPress={inbox.refresh} />}>
    <Status loading={inbox.loading} error={inbox.error} /><Status loading={action.busy} error={action.error} message={action.message} />
    <Button secondary label="Mark all as read" disabled={action.busy || !unread} onPress={() => void action.run(() => writeWorkflow("/me/notifications/read-all", "POST"), "Inbox marked as read.")} />
    {!inbox.loading && !inbox.error && !inbox.data?.length && <Empty>Your inbox is empty.</Empty>}
    {inbox.data?.map(row => <Card key={row.id} title={row.title} subtitle={textDate(row.created_at)}>
      <Badge value={row.read_at ? "read" : "unread"} /><Body>{row.body}</Body>
      {!row.read_at && <Button secondary label="Mark as read" disabled={action.busy} onPress={() => void action.run(() => writeWorkflow(`/notifications/${row.id}/read`, "POST"), "Marked as read.")} />}
    </Card>)}
    <Body muted>External email and push notifications remain disabled until the university approves delivery policy.</Body>
  </Section>;
}
