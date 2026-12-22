"use client";

import { useRouter } from "next/navigation";
import {
  useEffect,
  useId,
  useRef,
  useState,
  useSyncExternalStore,
  type FormEvent,
} from "react";
import { useFieldArray, useForm, useWatch } from "react-hook-form";

import {
  ChoiceGroup,
  QuestionBlock,
  clearDraft,
  loadDraft,
} from "@/entities/poll";
import {
  api,
  ApiError,
  apiErrorMessage,
  ensureSession,
  jsonHeaders,
  read,
} from "@/shared/api/client";

import {
  type CreateInput,
  type PollDraft,
  normalizeDraft,
  optionError,
  questionError,
} from "./model";
import styles from "./editor.module.css";

type Props = {
  initialDraft?: PollDraft;
  onCreate?: (draft: CreateInput) => void | Promise<void>;
};

const subscribeToHydration = () => () => {};
const clientSnapshot = () => true;
const serverSnapshot = () => false;

const EMPTY_DRAFT = { question: "", options: [{ label: "" }, { label: "" }] };

export function CreatePollForm({ initialDraft, onCreate }: Props) {
  const hydrated = useSyncExternalStore(
    subscribeToHydration,
    clientSnapshot,
    serverSnapshot,
  );
  const id = useId();
  const router = useRouter();
  const request = useRef<{ payload: string; key: string } | null>(null);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  const [failure, setFailure] = useState("");
  const {
    control,
    register,
    handleSubmit,
    getValues,
    reset,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<PollDraft>({ defaultValues: initialDraft ?? EMPTY_DRAFT });
  const { fields, append, remove } = useFieldArray({
    control,
    name: "options",
  });
  const values = useWatch({ control });
  const previewChoices = fields.map((_, index) => ({
    id: `${id}-preview-option-${index}`,
    label: values.options?.[index]?.label || `Вариант ${index + 1}`,
  }));

  useEffect(() => {
    const draft = initialDraft ? undefined : loadDraft();
    if (draft) {
      reset({
        question: draft.question,
        options: draft.options.map((label) => ({ label })),
      });
      clearDraft();
    }
  }, [initialDraft, reset]);

  function submit(event: FormEvent<HTMLFormElement>) {
    void handleSubmit(async (draft) => {
      setFailure("");
      const input = normalizeDraft(draft);
      try {
        if (onCreate) {
          await onCreate(input);
          return;
        }
        const payload = JSON.stringify(input);
        if (request.current?.payload !== payload) {
          const bytes = crypto.getRandomValues(new Uint8Array(16));
          const key = Array.from(bytes, (byte) =>
            byte.toString(16).padStart(2, "0"),
          ).join("");
          request.current = { payload, key };
        }
        await ensureSession();
        const poll = read(
          await api.POST("/api/v1/polls", {
            params: {
              header: {
                ...jsonHeaders,
                "Idempotency-Key": request.current.key,
              },
            },
            body: input,
          }),
        );
        router.push(`/host/${encodeURIComponent(poll.code)}`);
      } catch (error) {
        let first = true;
        if (error instanceof ApiError) {
          for (const issue of error.errors) {
            const message =
              issue.code === "duplicate_option"
                ? "Этот вариант уже есть."
                : "Проверьте значение.";
            const option = /^options\.(\d+)$/.exec(issue.field);
            if (
              issue.field === "question" ||
              (option && Number(option[1]) < draft.options.length)
            ) {
              const field =
                issue.field === "question"
                  ? "question"
                  : (`options.${Number(option?.[1])}.label` as const);
              setError(
                field,
                { type: "server", message },
                { shouldFocus: first },
              );
              first = false;
            }
          }
        }
        setFailure(apiErrorMessage(error));
      }
    })(event);
  }

  return (
    <div className={styles.layout}>
      <section>
        <h1 className={styles.title}>Создать опрос</h1>
        <p className={styles.note}>
          Один вопрос и от двух до шести вариантов. Ссылка действует 7 суток.
        </p>
        <form
          className={styles.form}
          onSubmit={submit}
          inert={!hydrated}
          aria-busy={!hydrated || isSubmitting}
          noValidate
        >
          <div className={styles.field}>
            <label htmlFor={`${id}-question`}>Вопрос</label>
            <textarea
              id={`${id}-question`}
              rows={3}
              placeholder="Что разберём на следующей встрече?"
              aria-invalid={Boolean(errors.question)}
              aria-describedby={
                errors.question ? `${id}-question-error` : undefined
              }
              {...register("question", { validate: questionError })}
            />
            {errors.question && (
              <p className={styles.error} id={`${id}-question-error`}>
                {errors.question.message}
              </p>
            )}
          </div>
          <fieldset className={styles.options}>
            <legend>Варианты ответа</legend>
            {fields.map((field, index) => {
              const inputId = `${id}-option-${index}`;
              const issue = errors.options?.[index]?.label;
              return (
                <div key={field.id} className={styles.field}>
                  <label htmlFor={inputId}>Вариант {index + 1}</label>
                  <div className={styles["option-row"]}>
                    <input
                      id={inputId}
                      aria-invalid={Boolean(issue)}
                      aria-describedby={issue ? `${inputId}-error` : undefined}
                      {...register(`options.${index}.label`, {
                        validate: (value) =>
                          optionError(value, index, getValues()),
                      })}
                    />
                    {fields.length > 2 && (
                      <button
                        type="button"
                        className="quiet-button"
                        aria-label={`Удалить вариант ${index + 1}`}
                        onClick={() => {
                          setSelected(null);
                          remove(index);
                        }}
                      >
                        <span aria-hidden="true">×</span>
                      </button>
                    )}
                  </div>
                  {issue && (
                    <p className={styles.error} id={`${inputId}-error`}>
                      {issue.message}
                    </p>
                  )}
                </div>
              );
            })}
          </fieldset>
          <div className={styles.actions}>
            <button
              type="button"
              className="quiet-button"
              disabled={fields.length >= 6}
              onClick={() => append({ label: "" })}
            >
              Добавить вариант
            </button>
            <button
              type="button"
              className={`quiet-button ${styles["preview-toggle"]}`}
              aria-expanded={previewOpen}
              aria-controls={`${id}-preview`}
              onClick={() => setPreviewOpen(!previewOpen)}
            >
              {previewOpen ? "Скрыть предпросмотр" : "Предпросмотр"}
            </button>
          </div>
          {failure && (
            <p className={styles.error} role="alert">
              {failure}
            </p>
          )}
          <button
            type="submit"
            className={`button ${styles.submit}`}
            disabled={isSubmitting}
          >
            {isSubmitting ? "Создаём опрос…" : "Создать опрос"}
          </button>
        </form>
      </section>
      <section
        id={`${id}-preview`}
        className={styles.preview}
        data-open={previewOpen}
      >
        <p className="eyebrow">Предпросмотр</p>
        <QuestionBlock question={values.question || "Ваш вопрос"} level={2} />
        <ChoiceGroup
          options={previewChoices}
          value={selected}
          onChange={setSelected}
          name={`${id}-preview-choice`}
          disabled={!hydrated}
        />
      </section>
    </div>
  );
}
