import { Suspense } from "react";
import { Shell } from "@/components/Shell";
import { CaseScreen } from "./CaseScreen";

// The case id is only known at request time, so everything under it streams in.
export default function CasePage() {
  return (
    <Suspense>
      <Shell>
        <CaseScreen />
      </Shell>
    </Suspense>
  );
}
