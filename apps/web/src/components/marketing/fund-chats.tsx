import { Reply } from "lucide-react";
import { Fragment } from "react";
import { Bubble, BUBBLE_SHADOW, IdleBar, Line, Meta, Spacer, TopBar } from "@/components/marketing/chat/bubbles";
import { boldSegments } from "@/lib/bold-text";
import chats from "@/lib/fund-chat.json";
import { cn } from "@/lib/utils";

// What the two people would see: FinBoy's own replies, checked against the bot by
// apps/api/tests/whatsapp/test_fund_page_chat.py. Drawn, with nothing to press.
const TIMES = { payer: ["9:02 am", "9:02 am", "7:30 pm"], home: ["6:41 pm", "6:41 pm", "6:55 pm", "6:55 pm"] } as const;

function Text({ text, sent }: { text: string; sent: boolean }) {
  return (
    <>
      {text.split("\n").map((line, index) => (
        <Fragment key={index}>
          {index > 0 ? <br /> : null}
          {boldSegments(line).map((part, at) => (part.bold ? <strong key={at}>{part.text}</strong> : <Line key={at} text={part.text} />))}
        </Fragment>
      ))}
      <Spacer sent={sent} />
    </>
  );
}

/** One phone of the pair, in the landing chat's own frame. */
export function FundChat({
  side,
  language,
  caption,
  today,
  you,
}: {
  side: "payer" | "home";
  language: "en" | "ml";
  caption: string;
  today: string;
  /** Who writes on this phone, for screen readers. */
  you: string;
}) {
  const messages = chats[language][side];
  return (
    <figure className="mx-auto flex w-full max-w-[24rem] flex-col">
      <figcaption className="mb-3 text-center text-sm font-semibold text-ink">{caption}</figcaption>
      <div className="wa-wallpaper flex flex-1 flex-col overflow-hidden rounded-[1.75rem] font-wa shadow-[0_24px_56px_-24px_rgb(14_16_19/0.4)] ring-1 ring-black/[0.06]">
        <TopBar typing={false} />
        <div className="flex-1 px-3 pt-3 pb-2">
          <p aria-hidden="true" className={cn("mx-auto w-fit rounded-[7.5px] bg-wa-in px-3 py-1 text-[12.5px] leading-4 text-wa-meta", BUBBLE_SHADOW)}>
            {today}
          </p>
          <ol className="mt-3">
            {messages.map((message, index) => {
              const mine = message.from === "you";
              const tail = messages[index - 1]?.from !== message.from;
              return (
                <li key={index} className={tail ? "mt-2.5 first:mt-0" : "mt-0.5"}>
                  <Bubble from={mine ? "you" : "finboy"} tail={tail}>
                    <div className="relative px-2.5 pt-1.5 pb-2">
                      <p>
                        <span className="sr-only">{mine ? you : "FinBoy"}: </span>
                        <Text text={message.text} sent={mine} />
                      </p>
                      <Meta time={TIMES[side][index] ?? ""} sent={mine} />
                    </div>
                    {message.buttons.length > 0 && (
                      <ul>
                        {message.buttons.map((label) => (
                          <li
                            key={label}
                            className="flex min-h-10 items-center justify-center gap-1.5 border-t border-black/10 px-3 py-1.5 text-center text-[15px] font-medium text-wa-button"
                          >
                            <Reply className="size-[1.125rem] shrink-0" aria-hidden="true" />
                            <span>
                              <Line text={label} />
                            </span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </Bubble>
                </li>
              );
            })}
          </ol>
        </div>
        <IdleBar />
      </div>
    </figure>
  );
}
