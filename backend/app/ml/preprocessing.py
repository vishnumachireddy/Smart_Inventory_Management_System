import numpy as np
import pandas as pd
from typing import Tuple, List, Dict


def engineer_time_series_features(df: pd.DataFrame, target_col: str = "quantity") -> pd.DataFrame:
    """
    Transforms a daily aggregated sales DataFrame with columns ['date', 'quantity']
    into a feature matrix with calendar, lag, and rolling statistics.
    """
    data = df.copy()
    data["date"] = pd.to_datetime(data["date"])
    data = data.sort_values("date").reset_index(drop=True)

    # Calendar features
    data["day_of_week"] = data["date"].dt.dayofweek
    data["is_weekend"] = data["day_of_week"].isin([5, 6]).astype(int)
    data["day_of_month"] = data["date"].dt.day
    data["month"] = data["date"].dt.month

    # Cyclical day of week encoding
    data["dow_sin"] = np.sin(2 * np.pi * data["day_of_week"] / 7.0)
    data["dow_cos"] = np.cos(2 * np.pi * data["day_of_week"] / 7.0)

    # Lag features
    for lag in [1, 2, 3, 7, 14]:
        data[f"lag_{lag}"] = data[target_col].shift(lag)

    # Rolling statistics (excluding current day to prevent data leakage)
    data["rolling_mean_7"] = data[target_col].shift(1).rolling(window=7, min_periods=1).mean()
    data["rolling_std_7"] = data[target_col].shift(1).rolling(window=7, min_periods=1).std().fillna(0)
    data["rolling_mean_14"] = data[target_col].shift(1).rolling(window=14, min_periods=1).mean()

    # Trend feature (linear sequence)
    data["time_trend"] = np.arange(len(data))

    return data


def time_based_train_test_split(df: pd.DataFrame, test_size_days: int = 7) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Splits the time series into train and test without temporal leakage.
    """
    if len(df) <= test_size_days:
        split_idx = max(1, int(len(df) * 0.8))
        return df.iloc[:split_idx], df.iloc[split_idx:]
    return df.iloc[:-test_size_days], df.iloc[-test_size_days:]
