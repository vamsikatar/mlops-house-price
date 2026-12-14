"""Stage 3: the quality gate. Exits with an error if the model is not good enough,
which stops the CI/CD pipeline before anything reaches users."""

import json
import sys

from house_price.config import MAX_MAE, MIN_IMPROVEMENT_OVER_BASELINE, MIN_R2, model_dir


def failures(metrics: dict) -> list[str]:
    improvement = 1 - metrics["mae"] / metrics["baseline_mae"]
    found = []
    if metrics["r2"] < MIN_R2:
        found.append(f"R2 {metrics['r2']:.3f} is below {MIN_R2}")
    if metrics["mae"] > MAX_MAE:
        found.append(f"average error ${metrics['mae']:,.0f} is above ${MAX_MAE:,}")
    if improvement < MIN_IMPROVEMENT_OVER_BASELINE:
        found.append(
            f"only {improvement:.0%} better than guessing the average, "
            f"need {MIN_IMPROVEMENT_OVER_BASELINE:.0%}"
        )
    return found


def main() -> None:
    metrics = json.loads((model_dir() / "metadata.json").read_text())["metrics"]
    found = failures(metrics)
    if found:
        sys.exit("Quality gate FAILED: " + "; ".join(found))
    print(f"Quality gate passed: R2 {metrics['r2']:.3f}, average error ${metrics['mae']:,.0f}")


if __name__ == "__main__":
    main()
