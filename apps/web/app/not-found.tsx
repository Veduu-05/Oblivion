import Link from "next/link";

export default function NotFound() {
  return <div className="shell py-24"><h1 className="mb-6 max-w-[14ch] text-5xl">This page isn’t available</h1><Link href="/challenges" className="btn">See open challenges</Link></div>;
}
