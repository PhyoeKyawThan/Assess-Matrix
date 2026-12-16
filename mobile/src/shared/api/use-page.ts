import { useEffect, useState } from "react";

export function usePage<T>(load: (page: number) => Promise<{ results: T[]; next: string | null; previous: string | null }>) {
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Awaited<ReturnType<typeof load>>>();
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let active = true;
    void load(page).then((next) => {
      if (active) setData(next);
    }).catch((caught: unknown) => {
      if (active) setError(caught instanceof Error ? caught.message : "The request could not be completed.");
    });
    return () => { active = false; };
  }, [load, page, revision]);
  function changePage(next: number) {
    setData(undefined);
    setError("");
    setPage(next);
    setRevision((count) => count + 1);
  }
  return { data, error, page, changePage, reload: () => changePage(page) };
}
