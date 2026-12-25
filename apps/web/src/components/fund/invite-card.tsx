"use client";

import { Check, Copy, MessageCircle } from "lucide-react";
import { useId, useState } from "react";
import { ProblemNotice } from "@/components/feedback/problem-notice";
import { ChoicePills } from "@/components/fund/choice-pills";
import { Button } from "@/components/ui/button";
import { useAction } from "@/hooks/use-action";
import { cancelInvitations, inviteToFund, type Fund, type FundInvitation, type FundLanguage, type FundPage } from "@/lib/api/fund";
import { formatDay, istDate } from "@/lib/dates";

const LANGUAGES = [
  { value: "en", label: "English" },
  { value: "hi", label: "हिंदी", lang: "hi" },
  { value: "ml", label: "മലയാളം", lang: "ml" },
] as const;

/** Nobody has joined yet: a one-time invitation the person forwards themselves on WhatsApp. */
export function InviteCard({ fund, canInvite, onChanged }: { fund: Fund; canInvite: boolean; onChanged: (page: FundPage) => void }) {
  const ids = useId();
  const action = useAction();
  const [language, setLanguage] = useState<FundLanguage>("en");
  const [made, setMade] = useState<FundInvitation | null>(null);
  const [copied, setCopied] = useState(false);
  const payer = fund.role === "payer";
  const until = made?.expires_on ?? (fund.invite ? istDate(fund.invite.expires_at) : null);

  async function make() {
    setCopied(false);
    const invitation = await action.run("invite", "The invitation wasn't made", () => inviteToFund(language));
    if (invitation) setMade(invitation);
  }

  async function copy() {
    if (!made) return;
    try {
      await navigator.clipboard.writeText(made.message);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  async function cancel() {
    const page = await action.run("cancel", "The invitation wasn't cancelled", cancelInvitations);
    if (page) {
      setMade(null);
      onChanged(page);
    }
  }

  return (
    <section aria-labelledby={`${ids}-title`} className="surface rounded-3xl p-5 sm:p-6">
      <h2 id={`${ids}-title`} className="text-lg font-semibold">
        {payer ? "Invite your family" : "Invite the person who sends the money"}
      </h2>
      <p className="mt-1 text-sm leading-relaxed text-ink-soft">
        Send the invitation on WhatsApp. They tap it, see what will be shared, and join. No password, and nothing to install.
      </p>
      {!canInvite ? (
        <p className="mt-4 text-sm">Invitations aren&apos;t available right now. Please try again later.</p>
      ) : made ? (
        <div className="mt-4 space-y-3" role="status">
          <p lang={language} className="rounded-2xl bg-white/70 p-4 text-sm leading-relaxed break-words ring-1 ring-ink/[0.06]">
            {made.message}
          </p>
          <div className="flex flex-wrap gap-2">
            <Button asChild size="lg">
              <a href={made.url} target="_blank" rel="noopener noreferrer">
                <MessageCircle aria-hidden="true" /> Send on WhatsApp
              </a>
            </Button>
            <Button variant="outline" size="lg" onClick={() => void copy()}>
              {copied ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />} {copied ? "Copied" : "Copy"}
            </Button>
          </div>
        </div>
      ) : (
        <div className="mt-4 max-w-md space-y-4">
          <ChoicePills
            name={`${ids}-language`}
            legend={payer ? "Which language does your family use?" : "Which language do they use?"}
            options={LANGUAGES}
            value={language}
            onChange={setLanguage}
          />
          <Button size="lg" disabled={action.busy !== null} onClick={() => void make()}>
            {action.busy === "invite" ? "Making it…" : fund.invite ? "Make a new invitation" : "Make the invitation"}
          </Button>
        </div>
      )}
      {action.problem && <ProblemNotice className="mt-4" problem={action.problem} />}
      {until && (
        <p className="mt-3 text-sm text-ink-soft">
          {made ? "It works once, until" : "The invitation you sent works until"} {formatDay(until)}.{" "}
          <button
            type="button"
            className="inline-flex min-h-11 items-center font-semibold text-ink underline underline-offset-4 disabled:opacity-50"
            disabled={action.busy !== null}
            onClick={() => void cancel()}
          >
            {action.busy === "cancel" ? "Cancelling…" : "Cancel it"}
          </button>
        </p>
      )}
    </section>
  );
}
