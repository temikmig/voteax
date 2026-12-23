import { CreatePollForm } from "@/features/create-poll";
import { AppHeader } from "@/shared/AppHeader";

export default function Home() {
  return (
    <main className="shell">
      <AppHeader home />
      <CreatePollForm />
    </main>
  );
}
