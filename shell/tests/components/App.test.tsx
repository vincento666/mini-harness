// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "../../src/App";

describe("App", () => {
  it("renders the shell placeholder", () => {
    render(<App />);
    expect(screen.getByText("mini-harness shell")).toBeInTheDocument();
  });
});
