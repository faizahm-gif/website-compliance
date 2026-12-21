import { Link } from "react-router-dom";

export default function NotFound({ what = "page" }: { what?: "page" | "scan" | "law" }) {
  const copy = {
    page: { title: "There is no page at this address", body: "Check the address, or start from a new scan." },
    scan: { title: "This scan isn't saved here", body: "Scans are kept in this browser only. It may have been run elsewhere or deleted." },
    law: { title: "This law isn't in the library", body: "Choose one of the laws the checker has stored." },
  }[what];
  return (
    <div className="mx-auto max-w-6xl px-5 py-20 sm:px-8">
      <h1 className="text-[2rem] font-bold tracking-[-0.02em]">{copy.title}</h1>
      <p className="mt-2 text-ink-soft">{copy.body}</p>
      <div className="mt-6 flex gap-5 font-semibold text-indigo-deep">
        <Link to="/" className="underline underline-offset-4">Start a new scan</Link>
        {what !== "page" && <Link to={what === "law" ? "/laws" : "/scans"} className="underline underline-offset-4">{what === "law" ? "Browse laws" : "See your scans"}</Link>}
      </div>
    </div>
  );
}
