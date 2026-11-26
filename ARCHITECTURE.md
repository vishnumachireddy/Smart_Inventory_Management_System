# StockSense Architecture & Engineering Specifications

## 1. Multi-Tenant Architectural Design

StockSense enforces multi-tenant store isolation at the database, service, and routing layers:
- Every business entity (`categories`, `products`, `inventory`, `stock_batches`, `stock_movements`, `purchase_orders`, `sales`, `notifications`) contains an indexed `store_id` foreign key.
- API requests transmit an optional `X-Store-Id` header.
- The `get_current_store` dependency verifies that the authenticated user possesses an active `store_memberships` link to that store before any query executes.
- If no header is supplied, the system seamlessly defaults to the user's primary assigned store.

```
[Client / UI]
      │
      ├─ Bearer JWT Token
      ├─ X-Store-Id: <store_id>
      ▼
[FastAPI Permission Dependency: get_current_store]
      │
      ├─ Validate Token Signature & Expiry
      ├─ Verify User Store Membership in store_memberships
      ▼
[Service Layer with Isolated Store Filter]
      │ (WHERE store_id = :current_store_id)
      ▼
[Neon PostgreSQL Relational Tables]
```

---

## 2. FEFO (First Expiry, First Out) Inventory Mechanics

Traditional inventory systems suffer from spoilage when older stock is sold after newly arrived shipments. StockSense eliminates this via FEFO:

```
POS Checkout (Quantity: Q)
      │
      ▼
[Filter Active Unexpired Batches: expiry_date >= today]
      │
      ▼
[Sort by earliest expiry_date ASC]
      │
      ├─ Loop: For batch in sorted_batches:
      │    alloc_qty = min(batch.current_quantity, remaining_Q)
      │    batch.current_quantity -= alloc_qty
      │    Create SaleBatchAllocation(sale_item_id, batch.id, alloc_qty)
      │    remaining_Q -= alloc_qty
      │    if remaining_Q == 0: break
      ▼
[Decrement Inventory quantity_on_hand]
      │
      ▼
[Insert Immutable StockMovement Record]
      │
      ▼
[Atomic DB Commit] (Rollback entirely if insufficient stock)
```

---

## 3. Statistical Demand Forecasting & Optimization Pipeline

### Time-Series Feature Matrix
From daily sales $y_t$:
- Calendar signals: $\sin\left(\frac{2\pi \cdot \text{dow}}{7}\right)$, $\cos\left(\frac{2\pi \cdot \text{dow}}{7}\right)$, weekend flags, day of month.
- Autoregressive lag features: $y_{t-1}, y_{t-2}, y_{t-3}, y_{t-7}, y_{t-14}$.
- Rolling moving window metrics: 7-day mean, 7-day standard deviation, 14-day mean.
- Linear sequence trend index.

### Mathematical Formulation
L2-regularized Ridge Regression is solved in closed-form without external C++ binary dependencies:
$$w = (X^T X + \alpha I)^{-1} X^T y$$

For future step $h \in [1, H]$, prediction intervals are computed using the validation Root Mean Squared Error (RMSE):
$$\hat{y}_{t+h} = x_{t+h} w$$
$$\text{Lower Bound} = \max(0, \hat{y}_{t+h} - 1.65 \times \text{RMSE})$$
$$\text{Upper Bound} = \hat{y}_{t+h} + 1.65 \times \text{RMSE}$$

### Reorder Recommendation Formulas
- **Lead-Time Demand:**
  $$\text{LTD} = \mu_{\text{daily}} \times L_{\text{supplier}}$$
- **Safety Stock (at 95% service level):**
  $$\text{SS} = 1.65 \times \sqrt{L_{\text{supplier}}} \times \sigma_{\text{daily}}$$
- **Reorder Point (ROP):**
  $$\text{ROP} = \text{LTD} + \text{SS}$$
- **Recommended Purchase Quantity:**
  $$\text{Order Qty} = \max\left(0, \lceil (\text{ROP} + 14 \cdot \mu_{\text{daily}}) - (\text{Available Stock} + \text{Incoming POs}) \rceil\right)$$
