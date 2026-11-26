"""Week 10 item 2: compare fixed training-only volume and zero-day segments.

Run: python -m src.simulation.run_segmentation
Only training labels and confirmed saved validation results are read.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import tomllib
from html import escape
from pathlib import Path
from uuid import uuid4

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.data.split import LONG_PATH, REPO_ROOT
from src.forecast.demo_artifacts import sha256
from src.simulation.loss_analysis import paired_decomposition
from src.simulation.segmentation import (
    LABELS,
    VOLUME,
    ZERO,
    segment_comparisons,
    segment_forecast_summary,
    segment_profile,
    training_segments,
)
from src.simulation.sensitivity_plots import STATUS_LABELS, load_plot_inputs

DEFAULT_CONFIG = REPO_ROOT / "configs/inventory_segmentation.toml"
SIMULATION_ROOT = REPO_ROOT / "reports/simulation"
OUTPUT_ROOT = SIMULATION_ROOT / "week10_segmentation"


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def verify_diagnostic_source(directory, batch_id, protocol):
    directory = Path(directory)
    info = json.loads((directory / "run_info.json").read_text(encoding="utf-8"))
    if (info.get("status") != "FINISHED" or info.get("run_id") != directory.name
            or info.get("source_run") != batch_id or info.get("test_evaluated") is not False
            or info.get("parameters_selected") is not False or not info.get("artifact_sha256")):
        raise ValueError("Need a FINISHED diagnostic run of the same validation source without selection")
    for name, digest in info["artifact_sha256"].items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or sha256(directory / relative) != digest:
            raise ValueError("Diagnostic source checksum/path mismatch")
    saved = json.loads((directory / "protocol.json").read_text(encoding="utf-8"))
    if (saved["source_protocol"] != protocol or saved["settings"]["analysis"]["split"] != "valid"
            or saved["settings"]["analysis"]["matching_tolerance"] != 0):
        raise ValueError("Diagnostic protocol disagrees with the archived validation batch")
    return info


def load_training_history(path, split):
    days = [f"d_{day}" for day in range(split["first_day"], split["train_end"] + 1)]
    history = pd.read_parquet(path, columns=["id", "d", "date", "sales"], filters=[("d", "in", days)])
    history["day"] = history.d.str.slice(2).astype(int)
    return history[["id", "day", "date", "sales"]]


def plot_segments(output, comparisons, base_id, source_id, threshold):
    base = comparisons.loc[comparisons.scenario_id.eq(base_id) & comparisons.baseline_policy.eq("historical")]
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 10, "svg.hashsalt": source_id}):
        fig, axes = plt.subplots(2, 2, figsize=(13, 9))
        fig.subplots_adjust(top=.88, bottom=.2, left=.085, right=.98, wspace=.3, hspace=.65)
        for column, (dimension, values, title) in enumerate((
                ("train_volume_group", VOLUME, "Mức bán từ train"),
                ("train_zero_group", ZERO, f"Ngày bán 0 từ train (ngưỡng {threshold:.0%})"))):
            block = base.loc[base.dimension.eq(dimension)].set_index("group").reindex(values)
            positions = np.arange(len(values))
            axes[0, column].bar(positions, block.mean_cost_change_usd, color="#315c84")
            axes[0, column].axhline(0, color="#777777", linewidth=.8)
            axes[0, column].set(title=title + ": phân vị − lịch sử", ylabel="Chênh trung bình (USD/chuỗi/168 ngày)")
            for i, row in enumerate(block.itertuples()):
                if pd.notna(row.mean_cost_change_usd):
                    axes[0, column].annotate(f"n={row.n_matched}/{row.n_total}", (i, row.mean_cost_change_usd),
                                            xytext=(0, 5 if row.mean_cost_change_usd >= 0 else -14),
                                            textcoords="offset points", ha="center", fontsize=9)
            axes[0, column].margins(y=.3)
            bottom = np.zeros(len(values))
            colors = ("#315c84", "#a55f29", "#a8b4bc", "#e3e7ea")
            for status, color in zip(STATUS_LABELS, colors):
                count = block["n_" + status].to_numpy()
                axes[1, column].bar(positions, count, bottom=bottom, label=STATUS_LABELS[status], color=color)
                bottom += count
            axes[1, column].set(title=title + ": đủ trạng thái", ylabel="Số chuỗi (mọi chuỗi trong nhóm)")
            for row in range(2):
                axes[row, column].set_xticks(positions, [LABELS[v] for v in values])
                axes[row, column].set_xlabel("Nhóm cố định từ train")
                axes[row, column].grid(axis="y", alpha=.18)
        handles, labels = axes[1, 0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(.5, .095), ncols=2, frameon=False, fontsize=9)
        fig.suptitle("Tuần 10, mục 2 — Kết quả cơ sở theo đặc điểm nhu cầu từ train", fontsize=14, y=.97)
        fig.text(.5, .015, f"Nguồn {source_id}; validation d_1606–d_1773. Chi phí/vận hành là giả định.\n"
                 "Nhóm mức bán chia ba phần theo trung bình train, hòa theo id; nhóm ngày bán 0 là cách chia khác.\n"
                 "Chỉ so tiền trên nhóm ghép đúng đáp ứng cả kỳ. Không cộng hai cách chia hoặc suy thành quy tắc khuyến nghị.",
                 ha="center", fontsize=8)
        fig.savefig(output / "segments.png", dpi=160, metadata={"Software": "inventory-segmentation"})
        fig.savefig(output / "segments.svg", metadata={"Date": None, "Creator": "inventory-segmentation"})
        plt.close(fig)


def write_report(output, comparisons, profile, quality, protocol, sources, threshold):
    base = comparisons.loc[comparisons.scenario_id.eq(protocol["base_scenario_id"])]
    joint = base.loc[base.dimension.eq("train_joint_group") & base.baseline_policy.eq("historical")]
    individual = base.loc[base.dimension.ne("train_joint_group")]
    q95 = quality.loc[quality["quantile"].eq(.95) & quality.lead_time_days.eq(3)
                       & quality.period_days.eq(10) & quality.dimension.ne("train_joint_group")]

    def table(frame):
        return '<div class="scroll">' + frame.to_html(index=False, border=0, na_rep="Không xác định",
                                                       float_format=lambda v: f"{v:.6g}") + '</div>'

    html = f'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>Tuần 10 — Phân nhóm từ train</title>
<style>body{{font:16px/1.6 system-ui;max-width:1250px;margin:32px auto;padding:0 20px;color:#26343c}}
img{{width:100%;height:auto}}.scroll{{overflow:auto}}table{{border-collapse:collapse;font-size:13px}}
th,td{{padding:7px;border:1px solid #ddd;text-align:right}}.note{{padding:16px;background:#f1f4f6}}</style>
<h1>Tuần 10, mục 2 — Mức bán và nhiều ngày bán 0</h1>
<p>Batch: <code>{escape(sources['sensitivity_run'])}</code>; chẩn đoán mục 1:
<code>{escape(sources['error_analysis_run'])}</code>. Các nguồn đã kiểm tra checksum.</p>
<div class="note">Phân nhóm chỉ dùng train d_1–d_1605; so kết quả validation d_1606–d_1773 đã lưu.
Không đọc nhãn validation/test để chia nhóm, học/mô phỏng lại hoặc chọn tham số mới.
Đây là hậu kiểm phát triển trên tập con đã chọn, chưa là khuyến nghị trước kỳ hoặc bằng chứng tiết kiệm trong kho thật.</div>
<h2>Định nghĩa và giả định mô tả</h2><ul>
<li>Trung bình và tỷ lệ 0 dùng ngày mở cửa kể từ lần bán dương đầu tiên trong train.
Ngày trước khi bắt đầu bán và ngày 25/12 giả định đóng cửa không nằm trong mẫu số.</li>
<li>low/middle/high: sắp toàn bộ 297 chuỗi theo trung bình train rồi id; chia ba phần bằng nhau, 99 chuỗi/phần.
Đây là nhóm tương đối trong tập con, không phải ngưỡng đơn vị bán được chuẩn hóa theo ngành.
Các giá trị bằng nhau tại ranh giới có thể nằm ở nhóm khác nhau do quy tắc phá hòa.</li>
<li>many_zero_days: ít nhất {threshold:.0%} ngày được tính có doanh số 0; fewer_zero_days: dưới ngưỡng.
Ngưỡng tự chọn để mô tả, không tối ưu bằng kết quả và không phải phân loại ngắt quãng chuẩn ngành.
M5 chỉ có doanh số, ngày bán 0 có thể do không có nhu cầu hoặc thiếu hàng ngoài thực tế.</li>
<li>Mức bán và tỷ lệ 0 là hai đặc điểm khác nhau. Bảng kết hợp giữ đủ sáu ô, cả ô rỗng;
không cộng ba phân hoạch với nhau. Thống kê mean_live/volume_group toàn kỳ không được dùng.</li></ul>
<h2>Đặc điểm train của mọi nhóm</h2>{table(profile)}
<h2>Cơ sở: chi phí và độ bao phủ theo từng đặc điểm</h2>
<p>Cơ sở L=3, lưu kho 20%/năm, phí đặt 0, mục tiêu 95%; tham số vận hành và giá trị hàng đều là giả định.
cost_change_usd = tổng tiền phân vị − baseline; relative_cost_change là tỷ lệ trên tổng tiền baseline.
mean_cost_change_usd lấy trung bình đều qua chuỗi ghép; macro_fill_rate là trung bình đều mức đáp ứng lượng.</p>
{table(individual)}
<a href="segments.png"><img src="segments.png" alt="Chi phí và đủ trạng thái theo nhóm train"></a>
<h2>Kết hợp mức bán × ngày bán 0, cơ sở so lịch sử</h2>{table(joint)}
<p>Tiền chỉ xác định cho nhóm ghép đúng, tiền baseline bằng 0 thì tỷ lệ tương đối null.
Giữ n_total và cả trạng thái chưa đạt/chưa ghép/không nhu cầu; nhóm rỗng có n=0 và tiền null.</p>
<h2>q95 tổng 10 ngày chưa nhân scale: điểm từng cửa sổ theo nhóm train</h2>{table(q95)}
<p>Điểm từ mục 1, trung bình đều từng chuỗi. Mỗi cửa sổ gán theo mốc ra dự báo; nhãn có thể sang cửa sổ sau
nếu vẫn trong validation. Tổng vượt d_1773 không chấm. coverage_le/lt không phải mức đáp ứng kho.
Sai lệch q−actual không phải bias dự báo trung bình; không suy nguyên nhân chi phí chỉ từ một chỉ số.</p>
<h2>Đủ 81 kịch bản và truy vết</h2><ul>
<li><a href="training_segments.csv">Định danh nhóm và thống kê train từng chuỗi</a> ·
<a href="segment_profile.csv">Đặc điểm nhóm</a></li>
<li><a href="segment_comparisons.csv">Chi phí/coverage đủ 81 kịch bản</a> ·
<a href="forecast_segments.csv">Dự báo từng kỳ tổng/phân vị/cửa sổ/nhóm</a></li>
<li><a href="segments.svg">Hình SVG</a> · <a href="protocol.json">Giao thức</a> ·
<a href="run_info.json">Kiểm tra/checksum</a></li></ul>
<p>Nhóm ghép có thể thay theo kịch bản; chưa so các ô đó như tác động riêng của tham số.
Giữ nguyên kết quả cũ. Kết luận nhóm là mô tả, chưa kiểm định độ chắc chắn; không biến lựa chọn rẻ nhất
sau khi biết nhu cầu thành khuyến nghị. Bước tiếp là thử cải tiến/quy tắc dự phòng có đo lường trên validation
trước đóng băng và test tồn kho chính. PyTorch vẫn là ứng viên, chưa có phân vị tổng GRU cho đặt hàng.</p></html>'''
    (output / "report.html").write_text(html, encoding="utf-8")


def run_segmentation(config_path=DEFAULT_CONFIG, output_root=OUTPUT_ROOT):
    with Path(config_path).open("rb") as stream:
        settings = tomllib.load(stream)
    sources, config = settings["sources"], settings["segmentation"]
    if (any(not isinstance(v, str) or not re.fullmatch(r"[0-9a-f]{32}", v) for v in sources.values())
            or config["split"] != "valid" or config["matching_tolerance"] != 0
            or config["volume_groups"] != list(VOLUME) or config["exclude_closed_days"] is not True):
        raise ValueError("Need pinned sources and the declared training-only validation segmentation")
    print("[1/4] Verifying confirmed batch and diagnostic sources", flush=True)
    batch = SIMULATION_ROOT / "week9_sensitivity" / sources["sensitivity_run"]
    diagnostic = SIMULATION_ROOT / "week10_error_analysis" / sources["error_analysis_run"]
    batch_info, protocol, choices, statuses, _ = load_plot_inputs(batch)
    diag_info = verify_diagnostic_source(diagnostic, batch.name, protocol)
    if sha256(LONG_PATH) != protocol["input_sha256"]:
        raise ValueError("Training input checksum differs from the confirmed source")
    source_hashes = {str(p): sha256(p / "run_info.json") for p in (batch, diagnostic)}
    print("[2/4] Building volume and zero-day segments using training labels only", flush=True)
    history = load_training_history(LONG_PATH, protocol["split"])
    threshold = config["many_zero_days_threshold"]
    segments = training_segments(history, protocol["split"], threshold)
    if set(segments.id) != set(statuses.id):
        raise ValueError("Training segments must cover every frozen series")
    choices = choices.loc[choices.matching_tolerance.eq(0)]
    statuses = statuses.loc[statuses.matching_tolerance.eq(0)]
    pairs = paired_decomposition(choices, protocol["costs"]["holding"]["days_per_year"])
    comparisons = segment_comparisons(pairs, statuses, segments)
    scores = pd.read_parquet(diagnostic / "forecast_per_series.parquet")
    if set(scores.id) != set(segments.id) or len(scores) != diag_info["n_forecast_scores"]:
        raise ValueError("Saved forecast scores must cover the complete frozen cohort")
    quality = segment_forecast_summary(scores, segments)
    profile = segment_profile(segments)
    output = Path(output_root) / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    receipt = {"schema_version": 1, "run_id": output.name, "status": "RUNNING", "sources": sources,
               "scope": "retrospective_validation_comparison_with_training_only_segments",
               "model_trained": False, "inventory_simulated": False, "parameters_selected": False,
               "test_evaluated": False, "validation_labels_used_for_segmentation": False}
    try:
        print("[3/4] Exporting segment profiles, costs, coverage and forecast errors", flush=True)
        write_json(output / "protocol.json", {"settings": settings, "source_protocol": protocol,
                                               "source_info_sha256": {Path(p).name: h for p, h in source_hashes.items()}})
        for name, frame in (("training_segments.csv", segments), ("segment_profile.csv", profile),
                            ("segment_comparisons.csv", comparisons), ("forecast_segments.csv", quality)):
            frame.to_csv(output / name, index=False)
        plot_segments(output, comparisons, protocol["base_scenario_id"], batch.name, threshold)
        write_report(output, comparisons, profile, quality, protocol, sources, threshold)
        for name in ("src/simulation/segmentation.py", "src/simulation/run_segmentation.py",
                     "src/simulation/error_analysis.py", "src/simulation/loss_analysis.py",
                     "tests/test_segmentation.py", "requirements-lock.txt"):
            destination = output / "snapshot" / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_ROOT / name, destination)
        destination = output / "snapshot/configs/inventory_segmentation.toml"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(config_path, destination)
        print("[4/4] Checking all archived source bytes stayed unchanged", flush=True)
        for folder, info in ((batch, batch_info), (diagnostic, diag_info)):
            if sha256(folder / "run_info.json") != source_hashes[str(folder)]:
                raise ValueError("Archived source metadata changed during segmentation")
            for name, digest in info["artifact_sha256"].items():
                if sha256(folder / name) != digest:
                    raise ValueError("Archived source changed during segmentation")
        if sha256(LONG_PATH) != protocol["input_sha256"]:
            raise ValueError("Training input changed during segmentation")
        receipt.update(status="FINISHED", n_series=len(segments), n_scenarios=statuses.scenario_id.nunique(),
                       volume_counts=segments.train_volume_group.value_counts().sort_index().to_dict(),
                       zero_day_counts=segments.train_zero_group.value_counts().sort_index().to_dict(),
                       n_profile_rows=len(profile), n_comparison_rows=len(comparisons), n_forecast_rows=len(quality),
                       artifact_sha256={p.relative_to(output).as_posix(): sha256(p) for p in output.rglob("*") if p.is_file()})
    except Exception as error:
        receipt.update(status="FAILED", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        write_json(output / "run_info.json", receipt)
    print(f"Segmentation run: {output.name}; status: FINISHED; source: {batch.name}")
    print(f"Series: {len(segments)}; scenarios: {receipt['n_scenarios']}; comparison rows: {len(comparisons)}; forecast rows: {len(quality)}")
    print(f"Training volume groups: {receipt['volume_counts']}; zero-day groups: {receipt['zero_day_counts']}")
    print("No training/simulation/test/parameter selection; groups use training labels only")
    print(f"Open report: {output / 'report.html'}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    run_segmentation(parser.parse_args().config)


if __name__ == "__main__":
    main()
