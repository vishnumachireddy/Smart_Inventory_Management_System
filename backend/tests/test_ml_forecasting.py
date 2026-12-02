import numpy as np
from app.ml.forecasting import RidgeRegressionNumPy
from app.ml.recommendations import InventoryOptimizationEngine
from app.ml.evaluation import calculate_metrics


def test_numpy_ridge_regression():
    # Linear function: y = 2*x1 + 3*x2 + 5
    X = np.array([
        [1.0, 2.0],
        [2.0, 3.0],
        [3.0, 4.0],
        [4.0, 5.0],
        [5.0, 6.0],
    ])
    y = np.array([13.0, 18.0, 23.0, 28.0, 33.0])

    model = RidgeRegressionNumPy(alpha=0.01)
    model.fit(X, y)

    test_X = np.array([[6.0, 7.0]])
    pred = model.predict(test_X)[0]

    # Expected: 2*6 + 3*7 + 5 = 38
    assert abs(pred - 38.0) < 0.5


def test_forecast_evaluation_metrics():
    y_true = np.array([10.0, 20.0, 30.0])
    y_pred = np.array([12.0, 18.0, 33.0])

    metrics = calculate_metrics(y_true, y_pred)
    assert "MAE" in metrics
    assert "RMSE" in metrics
    assert "WAPE" in metrics
    assert metrics["MAE"] > 0
    assert metrics["WAPE"] > 0


def test_ai_assistant_grounding(client, admin_headers):
    # Query assistant about low stock
    res = client.post(
        "/api/v1/ai/assistant/chat",
        json={"question": "Which products are low in stock?"},
        headers=admin_headers
    )
    assert res.status_code == 200
    data = res.json()
    assert "answer" in data
    assert data["intent"] in {"stock_status", "inventory_intelligence"}
    assert "suggested_actions" in data
