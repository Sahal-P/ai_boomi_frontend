import type { Metadata } from "next";
import { LegalPage } from "@/components/legal/legal-page";
import { BUSINESS } from "@/lib/business";

export const metadata: Metadata = {
  robots: { index: true, follow: true },
  alternates: { canonical: "/privacy-policy" },
  title: "Privacy Policy",
  description: "What FinBoy keeps, what it never keeps, who processes it, and how to delete it.",
};

export default function PrivacyPolicyPage() {
  return (
    <LegalPage title="Privacy Policy" updated="25 December 2026">
      <p>
        FinBoy helps you keep track of your own money: what came in, what went out and what is due.
        This page says exactly what we keep, what we never keep, and how to delete everything.
      </p>

      <h2>What we keep</h2>
      <ul>
        <li>
          Your money records: the amount, date, money in or out, who you paid or who paid you, the
          category, and any dues you add. Clear diary entries are saved; FinBoy asks you to check
          some entries before counting them, such as possible duplicates.
        </li>
        <li>The name you give FinBoy when you first sign in on the website.</li>
        <li>
          How you sign in: an encrypted copy of your WhatsApp number (shown to you masked, and used
          for messages you ask for, like a place opening up, a reminder or the coach&apos;s nudges, for
          one message on your first evening and for a Home Fund&apos;s messages), or a one-way code that
          identifies your Google account plus an
          encrypted copy of its email address. We don&apos;t keep your photo.
        </li>
        <li>
          Your chats with FinBoy, typed or spoken: the words of each question (on the website a
          voice question is kept as its text, never as audio) and FinBoy&apos;s answer, so you can
          pick up where you left off on the website or WhatsApp. If you turn on the coach&apos;s
          WhatsApp messages, each one FinBoy sends is kept in the same chat.
        </li>
        <li>
          If you agree when FinBoy asks on WhatsApp: your WhatsApp messages to FinBoy and its
          replies, your voice notes (the recording and the words FinBoy heard) and the photos you
          send, with when each was sent and whether it was delivered and read. Card, account and
          phone numbers, UPI IDs and login codes that you type are hidden before a message is kept;
          a photo is kept as you sent it. Statement PDFs are never kept as files. FinBoy&apos;s
          spoken replies are kept as the words it said.
        </li>
        <li>
          What FinBoy remembers about you to give more personal answers, like your goals, who
          people are to you or how your income comes, including a lasting fact a diary message
          states, like who your milkman is (the fact only, never the message). With each memory and
          chat summary we may keep a list of numbers that helps FinBoy find the right ones; it is
          deleted with them. You can see, edit or delete each memory, or turn memory off, on the
          Memory page.
        </li>
        <li>
          Changes Ask FinBoy offers to make to your records (categories, payee names, payments
          between your own accounts, budgets and the savings goal), and, once you apply them, what
          each changed field was before and after, so one Undo can put them back. Nothing changes
          until you tap Apply. They are deleted with your account.
        </li>
        <li>
          If you&apos;re in a Home Fund (one balance shared by someone who sends money home and one
          person at home): which side you&apos;re on, the name you give for the other person to see,
          the money sent (the rupees, the day, who added it and, if you say it, the foreign amount),
          which entries came out of the fund, what the person at home shares, and when each of you
          joined or left. An invitation&apos;s code is kept only in a form that can&apos;t be read
          back.
        </li>
        <li>
          Records of your choices (confirm, change, undo), consent and reminder settings, daily
          usage counts, and a short history of account events. These never contain amounts,
          names or messages.
        </li>
        <li>
          If you send feedback: your message, whether it&apos;s a problem, an idea or something
          else, the FinBoy screen you sent it from, its status and, if you add one, one screenshot.
          The screenshot is redrawn on your device first, so the file&apos;s location and camera
          details never reach us, and it is stored privately.
        </li>
        <li>
          Where you found FinBoy: when you open a FinBoy page with the WhatsApp button, the
          link&apos;s campaign tags (like &ldquo;instagram&rdquo;), the page, its language, whether
          it opened in Instagram&apos;s, Facebook&apos;s or another browser, on Android, iPhone or a
          computer, and when you opened it and tapped the button. The message the button types in
          ends with a short random code, like &ldquo;(ref K7Q2MX)&rdquo;, so a sign-up can be
          matched to that visit; your browser keeps the code only until you close that tab. No IP
          address, cookie, device ID or ad click ID is kept.
        </li>
        <li>
          If you connect Gmail: read-only access, an encrypted access token, and short snippets
          (at most 80 characters per field) that show where a figure came from.
        </li>
        <li>
          If you set up Premium or a Home Fund: Razorpay collects receipt contact details in its checkout. When you
          start from WhatsApp, FinBoy gives Razorpay your WhatsApp number, so you don&apos;t have to
          type it. FinBoy keeps your plan dates and payment records, including the amount, status,
          coverage, payment method and provider reference. It also keeps how far you got with starting
          your free trial: the times, why a payment failed, what you said stopped you and the kind of
          browser you used.
        </li>
      </ul>

      <h2>What we never keep</h2>
      <ul>
        <li>
          Your WhatsApp messages, voice notes and photos, unless you agree that FinBoy keeps them.
          Until then, diary messages like &ldquo;chai 20&rdquo; are kept only as the record you
          save.
        </li>
        <li>What you type or say to quick add — only the record you save.</li>
        <li>Statement PDFs, full emails, login codes, Google sign-in tokens or passwords.</li>
        <li>
          The card numbers, UPI IDs, bank account details, PINs or OTPs that payments to FinBoy
          need. These stay with Razorpay and your bank. Never send FinBoy a PIN or OTP.
        </li>
      </ul>

      <h2>Who helps us process it</h2>
      <p>
        To understand what you say or send, FinBoy uses these services, only for that request and
        without letting them keep or train on your data where they offer that choice: OpenAI
        (reading text, screenshots and speech, answering your questions with the figures from your
        records, the memories and the recent chat that each answer needs, looking up public prices
        and loan rates on the web with a short search that never includes your records, and turning
        memories, chat summaries and searches into numbers that help find the right ones), Liquid AI (quickly telling what a message, question
        or photo is about, so common ones are answered sooner), DeepSeek (reading masked diary
        and Quick Add text, answering questions with relevant chat history, memories and ledger
        figures, summarizing chats, wording coach reminders, reading minimized email text and
        reading payment screenshots and bills, when enabled), Sarvam AI (speech in English, Hindi
        and Malayalam, and spoken Malayalam replies), Groq (speech in English and Hindi), Resemble
        (spoken English and Hindi replies), Meta (delivering WhatsApp messages), Cloudflare
        (storing the voice notes and photos FinBoy keeps, if you agree, and feedback screenshots) and Google (sign-in and, if
        you connect it, Gmail). If you pay for Premium or a Home Fund, Razorpay processes the payment and
        receives your phone number, and your email address if it asks for one. FinBoy never sells your data
        and never shows ads.
      </p>
      <p>
        DeepSeek caches request context on disk. DeepSeek says it generally clears unused cache
        entries within a few hours to a few days.
      </p>

      <h2>Who sees what in a Home Fund</h2>
      <ul>
        <li>
          You&apos;re in one only if you start it or accept an invitation, and you can leave at any
          time.
        </li>
        <li>Both of you see the money added, the total spent and what&apos;s left.</li>
        <li>
          The person who sends the money also sees each month&apos;s totals by category, like
          groceries or bills, unless the person at home turns that off. They see single entries (the
          day, who was paid, the category and the amount) only if the person at home chooses to
          share them.
        </li>
        <li>
          They never see an entry kept private, or the messages, voice notes, photos, chats with Ask
          FinBoy or memories of the person at home.
        </li>
        <li>
          When either of you leaves or deletes their account, the fund closes, and neither sees
          anything of the other&apos;s from then on. The person at home keeps their own records.
        </li>
        <li>
          FinBoy messages the person who sends the money when the fund runs low and once a week, in
          their own evening, which it works out from their number&apos;s country code. They can turn
          either message off.
        </li>
      </ul>

      <h2>What FinBoy&apos;s team can see</h2>
      <p>
        The few people who run FinBoy can see who you are and your account activity, to keep the
        service working and to help you: your name, phone number and email address, when you joined
        and last used FinBoy, your plan and Premium payments, daily usage counts, whether messages
        were delivered, whether WhatsApp or Google is linked, and whether you&apos;re in a Home Fund,
        with whom and whether it&apos;s paid for, never its amounts. If you agreed that FinBoy keeps
        your messages, they can also read them, listen to your voice notes, see your photos and
        read your chats with Ask FinBoy from that day on, to help you, fix mistakes and make FinBoy
        better and more personal. Each time one of them opens your messages, a voice note or a
        photo, it is recorded. They read the feedback you send and see its screenshot, and each
        time one of them opens it, that is recorded too. Apart from what you wrote or said in those
        messages and your feedback, they don&apos;t see your records, amounts, who you paid or what FinBoy remembers about you. They can pause
        or erase an account, for example when you ask, and every such step is recorded.
      </p>

      <h2>How long we keep it</h2>
      <p>
        As long as you have an account. Kept messages, voice notes and photos stay until you clear
        your chat history or delete your account. Feedback and its screenshot stay until you delete
        it on the Send feedback page or delete your account. A WhatsApp sign-up that never says yes is
        forgotten after seven days. A page visit that leads to no sign-up is deleted after 90 days;
        when you delete your account, your visit stays only as an anonymous count. The money added to
        a Home Fund is deleted with the account of the person at home. Backups are kept for
        seven days and then deleted. One a day is encrypted and kept at Cloudflare for the same seven
        days, so that losing our server can&apos;t lose your diary; only FinBoy can open it. When you
        delete your account, payment records stay as FinBoy&apos;s sales records, as tax and
        accounting law requires, without your email address or phone number.
      </p>

      <h2>Your choices</h2>
      <ul>
        <li>Export your records, chats and memories any time from Privacy &amp; data.</li>
        <li>
          Download your entries as an Excel or CSV file from Transactions, or send
          &ldquo;excel&rdquo; to FinBoy on WhatsApp. FinBoy never keeps the file. To send it on
          WhatsApp it goes through Meta, which keeps uploads for up to 30 days.
        </li>
        <li>
          On the Memory page, edit or delete what FinBoy remembers, turn memory off, or clear your
          chat history. On WhatsApp, send &ldquo;memory off&rdquo;, &ldquo;forget everything&rdquo;
          or &ldquo;clear chat history&rdquo;.
        </li>
        <li>
          The coach&apos;s WhatsApp messages come only if you ask for them, at most one a day: send
          &ldquo;coach on&rdquo; or &ldquo;coach off&rdquo;.
        </li>
        <li>
          When FinBoy asks on WhatsApp whether it may keep your messages, you can say No thanks;
          FinBoy works the same either way. To delete the messages, voice notes and photos it kept,
          send &ldquo;clear chat history&rdquo; or clear it on the Memory page.
        </li>
        <li>Send STOP on WhatsApp to stop all messages; send START to turn them back on.</li>
        <li>
          See what happened to the feedback you sent, or delete it, on the Send feedback page in
          the account menu.
        </li>
        <li>
          Delete your account from Privacy &amp; data → Delete my account. Your records, dues,
          chats, kept messages, voice notes and photos, feedback, memories, sign-ins, Gmail access, receipt
          contact details and AutoPay go at once; only a count of account events and your payment
          records remain.
        </li>
      </ul>

      <h2>Contact and grievances</h2>
      <p>
        {BUSINESS.name ? `FinBoy is run by ${BUSINESS.name}. ` : null}Under India&apos;s Digital
        Personal Data Protection Act you can ask what we hold, correct it, or have it erased. Write
        to{" "}
        {BUSINESS.grievanceOfficer ? `our grievance officer, ${BUSINESS.grievanceOfficer}, at ` : "us at "}
        <a href={`mailto:${BUSINESS.email}`} className="font-semibold underline underline-offset-4">
          {BUSINESS.email}
        </a>
        .
      </p>
    </LegalPage>
  );
}
