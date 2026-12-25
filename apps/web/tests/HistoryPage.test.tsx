import { render, screen } from "@testing-library/react";

vi.mock("next/link", () => ({ default: ({ href, children, ...p }: any) => <a href={href} {...p}>{children}</a> }));

import HistoryPage from "@/app/history/page";

test("history items link to the saved run so a report can be reopened", async () => {
  localStorage.setItem("athena:history", JSON.stringify([
    { id: "run-42", topic: "MCP adapters", ts: Date.now() },
  ]));
  render(<HistoryPage />);
  const link = await screen.findByRole("link", { name: /MCP adapters/i });
  expect(link).toHaveAttribute("href", "/runs/run-42");
});
