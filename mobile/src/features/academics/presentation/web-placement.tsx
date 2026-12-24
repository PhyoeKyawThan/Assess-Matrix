import { LocaleText } from "@/shared/i18n/localized-text";

import { Icon } from "@/shared/components/icon";
import { useI18n } from "@/shared/i18n/i18n-provider";

export const problem = (error: unknown) => error instanceof Error ? error.message : "The request failed.";

export { useAcademicTerms } from "../application/use-academic-terms";

export function Steps({ labels, current }: { labels: readonly string[]; current: number }) {
  const { t } = useI18n();
  return (
    <ol className="am-steps" aria-label={t("Workflow steps")}>
      {labels.map((label, index) => (
        <li key={label} data-done={index + 1 < current} aria-current={current === index + 1 ? "step" : undefined}>
          <span className="am-step-number" aria-hidden="true">{index + 1 < current ? "✓" : index + 1}</span>{t(label)}
        </li>
      ))}
    </ol>
  );
}

export function Pager({ page, previous, next, onChange }: {
  page: number; previous: string | null; next: string | null; onChange: (page: number) => void;
}) {
  const { t } = useI18n();
  if (!previous && !next) return null;
  return (
      <nav className="am-pager" aria-label={t("Result pages")}>
      <button className="am-button" type="button" aria-label={t("Previous page")} disabled={!previous} onClick={() => onChange(page - 1)}><Icon name="back" size={16} />{" "}<LocaleText>Previous</LocaleText></button>
      <span className="am-pager-status" role="status" aria-live="polite"><LocaleText>Page</LocaleText> {page}</span>
      <button className="am-button" type="button" aria-label={t("Next page")} disabled={!next} onClick={() => onChange(page + 1)}><LocaleText>Next</LocaleText>{" "}<Icon name="next" size={16} /></button>
    </nav>
  );
}
