import { CreatePollForm } from "@/features/create-poll";

export default function Home() {
  return (
    <main className="shell">
      <header className="wordmark">Из зала</header>
      <CreatePollForm />
    </main>
  );
}
