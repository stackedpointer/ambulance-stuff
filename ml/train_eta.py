"""
Trains the arrival-time model: three LightGBM models per city.

  low  model: the 10th percentile time (1 trip in 10 is faster)
  mid  model: the 50th percentile time (the typical trip)
  high model: the 90th percentile time (1 trip in 10 is slower)

So each road gets a range [low, high] that should hold the real time about
80% of the time. This "quantile regression" is what lets the green lights
know how sure they are.

Trained on simulator runs TRAIN_SEEDS, checked on TEST_SEED (never seen).

Run:  python -m ml.train_eta   (setup_model.py does this for you)
"""

import os

import lightgbm
import pandas

import config
from city.load_map import get_city
from ml.features import FEATURE_NAMES
from ml.make_dataset import dataset_path

MODEL_SETTINGS = {"objective": "quantile", "learning_rate": 0.05, "num_leaves": 31,
                  "min_data_in_leaf": 50, "verbose": -1}
NUMBER_OF_TREES = 300


def load_runs(graph, seeds):
    tables = []
    for seed in seeds:
        tables.append(pandas.read_csv(dataset_path(graph, seed)))
    return pandas.concat(tables, ignore_index=True)


def train_one(table, quantile):
    settings = dict(MODEL_SETTINGS)
    settings["alpha"] = quantile
    data = lightgbm.Dataset(table[FEATURE_NAMES], label=table["target_s"])
    return lightgbm.train(settings, data, num_boost_round=NUMBER_OF_TREES)


def main():
    city = get_city()
    train = load_runs(city, config.TRAIN_SEEDS)
    test = load_runs(city, [config.TEST_SEED])
    print("Training rows:", len(train), " Test rows:", len(test))

    folder = os.path.join(config.MODEL_FOLDER, city.name)
    os.makedirs(folder, exist_ok=True)
    guesses = {}
    for name, quantile in [("low", config.LOW_QUANTILE), ("mid", 0.5), ("high", config.HIGH_QUANTILE)]:
        print("Training", name, "model...")
        model = train_one(train, quantile)
        model.save_model(os.path.join(folder, "eta_" + name + ".txt"))
        guesses[name] = model.predict(test[FEATURE_NAMES])

    # Check on the unseen run: typical error, and how often the real time is in the range.
    real = list(test["target_s"])
    empty_road = list(test["free_flow_s"])
    model_error = 0.0
    empty_road_error = 0.0
    inside = 0
    for index in range(len(real)):
        model_error = model_error + abs(guesses["mid"][index] - real[index])
        empty_road_error = empty_road_error + abs(empty_road[index] - real[index])
        low, mid, high = sorted([guesses["low"][index], guesses["mid"][index], guesses["high"][index]])
        if low <= real[index] <= high:
            inside = inside + 1

    text = ("Checked on simulator run %d (never seen in training):\n"
            "  typical error, empty-road time: %.1f s\n"
            "  typical error, our model:       %.1f s\n"
            "  real time inside the range:     %.1f%% (aim: %.0f%%)\n"
            % (config.TEST_SEED, empty_road_error / len(real), model_error / len(real),
               100 * inside / len(real), 100 * (config.HIGH_QUANTILE - config.LOW_QUANTILE)))
    print(text)
    with open(os.path.join(folder, "model_check.txt"), "w") as f:
        f.write(text)
    print("Models saved in", folder)


if __name__ == "__main__":
    main()
