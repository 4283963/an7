import os
import pandas as pd

DATA_FILE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "garbage_flow.csv"
)


def load_garbage_data() -> pd.DataFrame:
    df = pd.read_csv(DATA_FILE_PATH)
    return df
