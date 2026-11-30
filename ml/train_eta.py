"""
Trains the arrival-time model: three LightGBM models per city.

  low  model: the 10th percentile time (a fast trip, 1 in 10 is faster)
  mid  model: the 50th percentile time (the typical trip)
  high model: the 90th percentile time (a slow trip, 1 in 10 is slower)

So for any road we get a range [low, high] that should contain the real
time about 80% of the time. This "quantile regression" is what lets the
green windows know how sure they are.

We train on simulator runs TRAIN_SEEDS and test on the separate run
TEST_SEED, which the model never saw.

Run:  python -m ml.train_eta
"""

import os

import lightgbm
import pandas

import config
from city.load_map import get_city
from ml.features import FEATURE_NAMES
from ml.make_dataset import dataset_path

MODEL_SETTINGS = {
    "objective": "quantile",
    "learning_rate": 0.05,
    "num_leaves": 31,
    "min_data_in_leaf": 50,
    "verbose": -1,
}
NUMBER_OF_TREES = 300


def model_folder(graph):
    folder = os.path.join(config.MODEL_FOLDER, graph.name)
    os.makedirs(folder, exist_ok=True)
    return folder


def load_runs(graph, seeds):
    tables = []
    for seed in seeds:
        tables.append(pandas.read_csv(dataset_path(graph, seed)))
    return pandas.concat(tables, ignore_index=True)


def train_one(features, target, quantile):
    settings = dict(MODEL_SETTINGS)
    settings["alpha"] = quantile
    data = lightgbm.Dataset(features, label=target)
    return lightgbm.train(settings, data, num_boost_round=NUMBER_OF_TREES)


# Share of rows where the real time is inside [low, high].
def coverage(low, high, real):
    inside = 0
    for index in range(len(real)):
        if low[index] <= real[index] <= high[index]:
            inside = inside + 1
    return inside / len(real)


def mean_abs_error(guess, real):
    total = 0
    for index in range(len(real)):
        total = total + abs(guess[index] - real[index])
    return total / len(real)


def report(test, low, mid, high, results_file):
    real = list(test["travel_time_s"])
    free_flow = list(test["free_flow_s"])

    lines = []
    lines.append("Arrival-time model, tested on simulator run %d (never seen in training)" % config.TEST_SEED)
    lines.append("")
    lines.append("Typical-time error (lower is better):")
    lines.append("  empty-road time (what v1 used): %.1f s" % mean_abs_error(free_flow, real))
    lines.append("  our model (middle guess):       %.1f s" % mean_abs_error(mid, real))
    lines.append("")
    target = 100 * (config.HIGH_QUANTILE - config.LOW_QUANTILE)
    lines.append("Range check (aim: real time inside the range about %.0f%% of the time):" % target)
    lines.append("  lookahead | inside range | average range width")

    lookaheads = list(test["lookahead_s"])
    for lookahead in config.LOOKAHEADS_SECONDS:
        picked_low = []
        picked_high = []
        picked_real = []
        for index in range(len(real)):
            if lookaheads[index] == lookahead:
                picked_low.append(low[index])
                picked_high.append(high[index])
                picked_real.append(real[index])
        widths = []
        for index in range(len(picked_real)):
            widths.append(picked_high[index] - picked_low[index])
        lines.append("  %5d s   |    %5.1f%%    |   %.1f s"
                     % (lookahead, 100 * coverage(picked_low, picked_high, picked_real),
                        sum(widths) / len(widths)))

    lines.append("")
    lines.append("  all       |    %5.1f%%" % (100 * coverage(low, high, real)))

    text = "\n".join(lines)
    print(text)
    os.makedirs(os.path.dirname(results_file), exist_ok=True)
    with open(results_file, "w") as f:
        f.write(text + "\n")


def main():
    city = get_city()
    train = load_runs(city, config.TRAIN_SEEDS)
    test = load_runs(city, [config.TEST_SEED])
    print("Training rows:", len(train), " Test rows:", len(test))

    folder = model_folder(city)
    predictions = {}
    names_and_quantiles = [
        ("low", config.LOW_QUANTILE),
        ("mid", 0.5),
        ("high", config.HIGH_QUANTILE),
    ]
    for name, quantile in names_and_quantiles:
        print("Training", name, "model...")
        model = train_one(train[FEATURE_NAMES], train["travel_time_s"], quantile)
        model.save_model(os.path.join(folder, "eta_" + name + ".txt"))
        predictions[name] = list(model.predict(test[FEATURE_NAMES]))

    # The three models are trained separately, so very rarely "low" can come
    # out above "mid". Sorting the three numbers fixes that.
    low = []
    mid = []
    high = []
    for index in range(len(test)):
        three = sorted([predictions["low"][index], predictions["mid"][index], predictions["high"][index]])
        low.append(three[0])
        mid.append(three[1])
        high.append(three[2])

    results_file = os.path.join(config.RESULTS_FOLDER, "eta_model_" + city.name + ".txt")
    report(test, low, mid, high, results_file)
    print("Models saved in", folder)


if __name__ == "__main__":
    main()
