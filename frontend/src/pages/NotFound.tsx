import { Link } from "react-router-dom";
import Message from "../components/Message";
import { usePageTitle } from "../lib/usePageTitle";

const COPY = {
  page: { title: "There is no page at this address", body: "Check the address, or start from a new scan." },
  scan: { title: "There is no scan at this address", body: "Check the link, or start a new scan." },
  law: { title: "This law isn't in the library", body: "Choose one of the laws the checker has stored." },
};

export default function NotFound({ what = "page" }: { what?: keyof typeof COPY }) {
  const { title, body } = COPY[what];
  usePageTitle("Not found");
  return (
    <Message title={title}>
      <p>{body}</p>
      <div className="mt-6 flex gap-5 font-semibold text-indigo-deep">
        <Link to="/" className="underline underline-offset-4">Start a new scan</Link>
        {what === "law" && <Link to="/laws" className="underline underline-offset-4">Browse laws</Link>}
        {what === "scan" && <Link to="/scans" className="underline underline-offset-4">See your scans</Link>}
      </div>
    </Message>
  );
}
