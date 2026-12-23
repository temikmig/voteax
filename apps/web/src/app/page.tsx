import { CreatePollForm } from "@/features/create-poll";
import { BrandMark } from "@/shared/BrandMark";
import { ThemePicker } from "@/shared/theme/ThemePicker";

export default function Home() {
  return (
    <main className="shell">
      <div className="theme-header">
        <header className="wordmark">
          <BrandMark />
        </header>
        <ThemePicker />
      </div>
      <CreatePollForm />
    </main>
  );
}
