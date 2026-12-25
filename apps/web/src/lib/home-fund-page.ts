/**
 * The public Home Fund pages, and every link to them, exist only in a build made with
 * FINBOY_HOME_FUND_PAGE=on (docs/home-fund-round/contract.md). Until the release the website
 * doesn't promise the feature anywhere. Read on the server when the page is built.
 */
export const HOME_FUND_PAGE = process.env.FINBOY_HOME_FUND_PAGE === "on";
