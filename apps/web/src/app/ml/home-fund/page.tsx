import type { Metadata, Viewport } from "next";
import { notFound } from "next/navigation";
import { FundLanding } from "@/components/marketing/fund-landing";
import { FUND_LANDING } from "@/lib/fund-landing-copy";
import { HIDDEN_PAGE, HOME_FUND_PAGE } from "@/lib/home-fund-page";
import { publicMetadata, SOCIAL_IMAGE } from "@/lib/seo/metadata";
import { publicNumber } from "@/lib/seo/public-number";

const copy = FUND_LANDING.ml;
const { title, description } = copy.metadata;

export const metadata: Metadata = HOME_FUND_PAGE
  ? {
      ...publicMetadata(copy.path, title, description),
      alternates: { canonical: copy.path, languages: { "en-IN": FUND_LANDING.en.path, "ml-IN": copy.path } },
      openGraph: { type: "website", siteName: "FinBoy", locale: "ml_IN", url: copy.path, title, description, images: [SOCIAL_IMAGE] },
    }
  : HIDDEN_PAGE;
export const viewport: Viewport = { themeColor: "#fed234" };

export default function MalayalamHomeFundPage() {
  if (!HOME_FUND_PAGE) notFound();
  return <FundLanding language="ml" copy={copy} number={publicNumber()} />;
}
