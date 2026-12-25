import type { Metadata, Viewport } from "next";
import { notFound } from "next/navigation";
import { FundLanding } from "@/components/marketing/fund-landing";
import { FUND_LANDING } from "@/lib/fund-landing-copy";
import { HIDDEN_PAGE, HOME_FUND_PAGE } from "@/lib/home-fund-page";
import { publicMetadata } from "@/lib/seo/metadata";
import { publicNumber } from "@/lib/seo/public-number";

const copy = FUND_LANDING.en;

export const metadata: Metadata = HOME_FUND_PAGE
  ? {
      ...publicMetadata(copy.path, copy.metadata.title, copy.metadata.description),
      alternates: { canonical: copy.path, languages: { "en-IN": copy.path, "ml-IN": FUND_LANDING.ml.path } },
    }
  : HIDDEN_PAGE;
export const viewport: Viewport = { themeColor: "#fed234" };

export default function HomeFundPage() {
  if (!HOME_FUND_PAGE) notFound();
  return <FundLanding language="en" copy={copy} number={publicNumber()} />;
}
