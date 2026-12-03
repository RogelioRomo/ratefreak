import Link from "next/link";
import { MissingState } from "@/components/ui/missing-state";
export default function NotFound() {
  return <MissingState title="Page not found." description="This page may have moved, or the address may be incorrect. Find your next title in the catalog, or start again from home." href="/" linkLabel="Go home">
    <Link href="/catalog">Browse the catalog</Link>
  </MissingState>;
}
