/**
 * The results screen must show the probability for the vaccine's own
 * minimum potency threshold (e.g. 67% for OPV), not always 80%.
 */

import React from "react";
import TestRenderer, { act } from "react-test-renderer";
import ResultsScreen from "../screens/ResultsScreen";
import DecisionBanner from "../components/DecisionBanner";
import { VACCINE_DB, computePosteriorSummary, makeDecision } from "../engine/arrhenius";

const OPV_SAMPLES = [0.62, 0.70, 0.66, 0.91, 0.75, 0.83, 0.68];

function renderText(element) {
  let renderer;
  act(() => {
    renderer = TestRenderer.create(element);
  });
  const text = renderer.root
    .findAll((node) => node.type === "Text")
    .map((node) => [].concat(node.props.children).join(""))
    .join("\n");
  act(() => renderer.unmount());
  return text;
}

describe("ResultsScreen", () => {
  test("OPV shows P(>=67%), not P(>=80%)", () => {
    const posterior = computePosteriorSummary(OPV_SAMPLES, VACCINE_DB.OPV.min_potency_threshold);
    const decision = makeDecision(posterior, "OPV");
    const text = renderText(
      <ResultsScreen
        route={{ params: { vaccine: "OPV", timestamps: [0, 3600], temperatures: [5, 5], posterior, decision } }}
        navigation={{ navigate: () => {} }}
      />
    );
    expect(text).toContain("≥67%");
    expect(text).not.toContain("≥80%");
    expect(text).toContain("71%"); // 5/7 samples >= 0.67; only 2/7 (29%) are >= 0.80
  });
});

describe("DecisionBanner", () => {
  test("falls back to the posterior's threshold probability", () => {
    const posterior = computePosteriorSummary(OPV_SAMPLES, VACCINE_DB.OPV.min_potency_threshold);
    const text = renderText(<DecisionBanner decision="INVESTIGATE" posterior={posterior} />);
    expect(text).toContain("71%");
    expect(text).not.toContain("29%");
  });
});
