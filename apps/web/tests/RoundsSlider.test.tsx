import { render, screen, fireEvent } from "@testing-library/react";
import { RoundsSlider } from "@/components/research/RoundsSlider";

test("emits selected round count", () => {
  let val = 0;
  render(<RoundsSlider onChange={(n) => (val = n)} />);
  fireEvent.change(screen.getByLabelText(/research rounds/i), { target: { value: "4" } });
  expect(val).toBe(4);
});

test("student cap keeps the slider at 2 rounds", () => {
  render(<RoundsSlider onChange={() => {}} max={2} value={5} />);
  const slider = screen.getByLabelText(/research rounds/i) as HTMLInputElement;
  expect(slider.max).toBe("2");
  expect(slider.value).toBe("2");
  expect(screen.getByText(/research rounds/i).textContent).toMatch(/2/);
});
