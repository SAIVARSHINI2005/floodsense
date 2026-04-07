"""
FloodSense - Model Training Script
Generates synthetic flood data and trains LightGBM + LSTM models.
"""

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler, MinMaxScaler
import lightgbm as lgb
import joblib
import os

# Try to import tensorflow for LSTM
try:
    import tensorflow as tf
    tf.get_logger().setLevel('ERROR')
    from tensorflow.keras.models import Sequential
    from tensorflow.keras.layers import LSTM, Dense, Dropout
    HAS_TF = True
except ImportError:
    HAS_TF = False
    print("WARNING: TensorFlow not found. LSTM model will use fallback.")


def generate_flood_data(n_samples=5000):
    """Generate synthetic flood dataset with realistic correlations."""
    np.random.seed(42)

    # --- Features ---
    rainfall = np.random.exponential(20, n_samples)
    rainfall = np.clip(rainfall, 0, 200)

    temperature = np.random.normal(30, 5, n_samples)
    humidity = np.random.uniform(40, 100, n_samples)
    wind_speed = np.random.exponential(10, n_samples)

    drainage_capacity = np.random.uniform(1, 10, n_samples)
    water_accumulation = np.random.uniform(0, 10, n_samples)
    elevation = np.random.uniform(1, 20, n_samples)
    soil_saturation = np.random.uniform(0, 100, n_samples)
    river_proximity = np.random.uniform(0, 10, n_samples)
    historical_floods = np.random.uniform(0, 1, n_samples)

    # --- Target: flood risk based on weighted factors ---
    risk_score = (
        rainfall * 0.35
        + (10 - drainage_capacity) * 3
        + water_accumulation * 2.5
        + (20 - elevation) * 0.8
        + soil_saturation * 0.15
        + (10 - river_proximity) * 1.2
        + historical_floods * 10
        + humidity * 0.1
        - wind_speed * 0.2
    )
    risk_score += np.random.normal(0, 5, n_samples)

    flood_risk = np.zeros(n_samples, dtype=int)
    flood_risk[risk_score > 30] = 1   # Medium
    flood_risk[risk_score > 50] = 2   # High
    flood_risk[risk_score > 70] = 3   # Critical

    # Strict logic: minimal rainfall & no standing water -> always low
    flood_risk[(rainfall < 1) & (water_accumulation < 1)] = 0

    data = pd.DataFrame({
        'rainfall_mm': rainfall,
        'temperature': temperature,
        'humidity': humidity,
        'wind_speed': wind_speed,
        'drainage_capacity': drainage_capacity,
        'water_accumulation': water_accumulation,
        'elevation': elevation,
        'soil_saturation': soil_saturation,
        'river_proximity': river_proximity,
        'historical_floods': historical_floods,
        'flood_risk': flood_risk,
    })
    return data


def train_lightgbm(data):
    """Train LightGBM classifier for instant flood-risk prediction."""
    features = [
        'rainfall_mm', 'temperature', 'humidity', 'wind_speed',
        'drainage_capacity', 'water_accumulation', 'elevation',
        'soil_saturation', 'river_proximity', 'historical_floods',
    ]
    X = data[features]
    y = data['flood_risk']

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    model = lgb.LGBMClassifier(
        n_estimators=200,
        max_depth=6,
        learning_rate=0.1,
        num_leaves=31,
        random_state=42,
        verbose=-1,
    )
    model.fit(X_scaled, y)
    return model, scaler


def generate_rainfall_timeseries(n_sequences=1000, seq_length=24):
    """Generate synthetic rainfall time-series sequences."""
    np.random.seed(42)
    sequences, targets = [], []

    for _ in range(n_sequences):
        base = np.random.exponential(10)
        trend = np.random.choice([-0.5, 0, 0.5, 1.0])
        noise = np.random.normal(0, 2, seq_length + 7)
        series = base + trend * np.arange(seq_length + 7) + noise
        series = np.maximum(series, 0)
        sequences.append(series[:seq_length])
        targets.append(series[seq_length:seq_length + 7])

    return np.array(sequences), np.array(targets)


def train_lstm(X_seq, y_seq):
    """Train LSTM rainfall forecaster (7-step ahead)."""
    if not HAS_TF:
        return None, None

    scaler = MinMaxScaler()
    scaler.fit(X_seq.reshape(-1, 1))

    X_scaled = scaler.transform(X_seq.reshape(-1, 1)).reshape(X_seq.shape)
    y_scaled = scaler.transform(y_seq.reshape(-1, 1)).reshape(y_seq.shape)
    X_lstm = X_scaled.reshape((X_scaled.shape[0], X_scaled.shape[1], 1))

    model = Sequential([
        LSTM(64, input_shape=(X_lstm.shape[1], 1), return_sequences=True),
        Dropout(0.2),
        LSTM(32),
        Dropout(0.2),
        Dense(16, activation='relu'),
        Dense(7),
    ])
    model.compile(optimizer='adam', loss='mse')
    model.fit(X_lstm, y_scaled, epochs=20, batch_size=32, verbose=1, validation_split=0.2)
    return model, scaler


if __name__ == '__main__':
    os.makedirs('models', exist_ok=True)

    # ----- LightGBM -----
    print("Generating synthetic flood data ...")
    flood_data = generate_flood_data(5000)

    print("Training LightGBM model ...")
    lgbm_model, lgbm_scaler = train_lightgbm(flood_data)
    joblib.dump(lgbm_model, 'models/lightgbm_model.pkl')
    joblib.dump(lgbm_scaler, 'models/lgbm_scaler.pkl')
    print("LightGBM model saved to models/")

    # ----- LSTM -----
    print("\nGenerating rainfall time-series data ...")
    X_seq, y_seq = generate_rainfall_timeseries()

    print("Training LSTM model ...")
    lstm_model, lstm_scaler = train_lstm(X_seq, y_seq)

    if lstm_model is not None:
        lstm_model.save('models/lstm_model.h5')
        joblib.dump(lstm_scaler, 'models/lstm_scaler.pkl')
        print("LSTM model saved to models/")
    else:
        # Save a flag so app.py knows to use fallback
        joblib.dump(None, 'models/lstm_model_fallback.pkl')
        print("LSTM model skipped – fallback will be used at runtime.")

    print("\n=== All models trained successfully! ===")
