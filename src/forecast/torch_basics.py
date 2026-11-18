"""Week 7, item 1: learn PyTorch on synthetic y = 2*x + 1 data.

Run: python -m src.forecast.torch_basics
This teaching example uses CPU only. It neither reads M5 nor saves a model.
"""

from __future__ import annotations

import argparse


def run_basics() -> None:
    # Keep PyTorch optional for the existing LightGBM/simulation commands.
    try:
        import torch
        from torch import nn
        from torch.utils.data import DataLoader, Dataset
    except ImportError as error:
        raise SystemExit(
            "PyTorch is unavailable. See docs/week7_pytorch.md for installation."
        ) from error

    torch.manual_seed(29)
    torch.set_num_threads(1)

    # Tensor: an array with shape, dtype, device and optional gradients.
    x = torch.linspace(-1.0, 1.0, 64, dtype=torch.float32).reshape(-1, 1)
    y = 2.0 * x + 1.0

    class ToyDataset(Dataset):
        """One index returns one input and its synthetic target."""

        def __len__(self):
            return len(x)

        def __getitem__(self, index):
            return x[index], y[index]

    dataset = ToyDataset()
    loader = DataLoader(
        dataset, batch_size=16, shuffle=True, num_workers=0,
        generator=torch.Generator().manual_seed(29),
    )
    batch_x, batch_y = next(iter(loader))
    print(f"PyTorch: {torch.__version__}; device: cpu; seed: 29")
    print("Data: synthetic y = 2*x + 1; M5 loaded: false")
    print(f"Tensor X: {tuple(x.shape)}; dtype: {x.dtype}; device: {x.device}")
    print(f"Dataset: {len(dataset)} samples; batches/epoch: {len(loader)}")
    print(f"One sample: X={tuple(dataset[0][0].shape)}, y={tuple(dataset[0][1].shape)}")
    print(f"One batch: X={tuple(batch_x.shape)}, y={tuple(batch_y.shape)}")

    # Linear(1, 1) learns y_hat = weight*x + bias; this is not a GRU/LSTM.
    model = nn.Linear(1, 1)
    loss_fn = nn.MSELoss()
    optimizer = torch.optim.SGD(model.parameters(), lr=0.1)

    def evaluate_mse():
        model.eval()
        with torch.no_grad():
            return loss_fn(model(x), y).item()

    initial_mse = evaluate_mse()
    print(f"Initial training MSE: {initial_mse:.8e}")
    epochs = 40
    for epoch in range(1, epochs + 1):
        model.train()
        for inputs, targets in loader:
            optimizer.zero_grad()  # Clear gradients from the previous batch.
            predictions = model(inputs)  # Forward pass.
            loss = loss_fn(predictions, targets)  # Measure prediction error.
            loss.backward()  # Compute parameter gradients with autograd.
            optimizer.step()  # Update the weight and bias.
        if epoch in (1, 10, 20, 40):
            print(f"Epoch {epoch:02d}/{epochs}: training MSE={evaluate_mse():.8e}")

    final_mse = evaluate_mse()
    model.eval()
    with torch.no_grad():
        # These midpoints are distinct from the 64 training inputs.
        check_x = ((torch.arange(16, dtype=torch.float32) + 0.5) / 8 - 1).reshape(-1, 1)
        check_mse = loss_fn(model(check_x), 2 * check_x + 1).item()
        prediction = model(torch.tensor([[0.5]], dtype=torch.float32)).item()

    values = torch.tensor([initial_mse, final_mse, check_mse, prediction])
    if not bool(torch.isfinite(values).all()) or not (
        final_mse < initial_mse and check_mse < 1e-4
    ):
        raise RuntimeError("Synthetic learning check failed; inspect the environment/output.")

    print(f"Learned weight: {model.weight.item():.6f}; bias: {model.bias.item():.6f}")
    print(f"Unseen synthetic inputs MSE: {check_mse:.8e}")
    print(f"Prediction for x=0.5: {prediction:.6f}; formula target: 2.000000")
    print("Synthetic learning check: PASS")
    print("M5 trained: false; validation/test scored: false; MLflow run created: false")


def main() -> None:
    argparse.ArgumentParser(description=__doc__).parse_args()
    run_basics()


if __name__ == "__main__":
    main()
