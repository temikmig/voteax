"use client";

import { useId, useState } from "react";
import { useFieldArray, useForm, useWatch } from "react-hook-form";

import { ChoiceGroup, QuestionBlock } from "@/entities/poll";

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

const EMPTY_DRAFT = { question: "", options: [{ label: "" }, { label: "" }] };

export function CreatePollForm({ initialDraft, onCreate }: Props) {
  const id = useId();
  const [previewOpen, setPreviewOpen] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  const [failure, setFailure] = useState("");
  const {
    control,
    register,
    handleSubmit,
    getValues,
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

  const submit = handleSubmit(async (draft) => {
    setFailure("");
    if (!onCreate) {
      setFailure(
        "Отправка опроса пока недоступна. Введённые ответы сохранены в форме.",
      );
      return;
    }
    try {
      await onCreate(normalizeDraft(draft));
    } catch (error) {
      setFailure(
        error instanceof Error
          ? error.message
          : "Не удалось создать опрос. Попробуйте ещё раз.",
      );
    }
  });

  return (
    <div className={styles.layout}>
      <section>
        <h1 className={styles.title}>Создать опрос</h1>
        <p className={styles.note}>
          Один вопрос и от двух до шести вариантов. Ссылка действует 7 суток.
        </p>
        <form className={styles.form} onSubmit={submit} noValidate>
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
        />
      </section>
    </div>
  );
}
