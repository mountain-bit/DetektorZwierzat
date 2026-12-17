import os
import subprocess
import tkinter as tk
from collections import defaultdict
from tkinter import messagebox, ttk

import customtkinter as ctk
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from core import (
    aggregate_hourly,
    aggregate_monthly,
    aggregate_species_ranking,
    compute_kpis,
    filter_records,
    load_all_results,
    load_result_json,
    parse_record_datetime,
)
from i18n import t
from ui.theme import (
    CHART_PALETTE,
    COLORS,
    font,
    make_card,
    make_primary_button,
    make_secondary_button,
    style_chart_axes,
)


def _unique_models(records):
    return sorted({r.get("model_used", "") for r in records if r.get("model_used")})


def _unique_dates(records):
    return sorted({dt.strftime("%Y-%m-%d") for r in records if (dt := parse_record_datetime(r))}, reverse=True)


def _unique_months(records):
    return sorted({dt.strftime("%Y-%m") for r in records if (dt := parse_record_datetime(r))}, reverse=True)


def _unique_species(records):
    return sorted({
        s["species_pl"] for r in records for s in r.get("species_summary", []) if s.get("species_pl")
    })


def _make_option_menu(parent, values, variable, command=None, width=170):
    return ctk.CTkOptionMenu(
        parent,
        values=values if values else ["-"],
        variable=variable,
        command=command,
        fg_color=COLORS["input"],
        button_color=COLORS["neutral"],
        button_hover_color=COLORS["neutral_hover"],
        dropdown_fg_color=COLORS["card"],
        dropdown_hover_color=COLORS["neutral"],
        text_color=COLORS["text"],
        font=font(12),
        width=width,
        height=32,
    )


def _show_empty_state(container, title: str, subtitle: str) -> None:
    for w in container.winfo_children():
        w.destroy()
    wrap = ctk.CTkFrame(container, fg_color="transparent")
    wrap.place(relx=0.5, rely=0.5, anchor="center")
    ctk.CTkLabel(wrap, text=title, font=font(15, "bold"), text_color=COLORS["text_soft"]).pack()
    ctk.CTkLabel(
        wrap, text=subtitle, font=font(12), text_color=COLORS["text_muted"],
        wraplength=420, justify="center",
    ).pack(pady=(6, 0))


def _render_kpi_cards(parent, kpis: dict) -> None:
    row = ctk.CTkFrame(parent, fg_color="transparent")
    row.pack(fill="x", pady=(0, 14))
    row.grid_columnconfigure((0, 1, 2, 3, 4), weight=1, uniform="kpi")

    specs = (
        (t("analysis.kpi.videos"), str(kpis["total_videos"]), t("analysis.kpi.videos_sub", count=kpis["videos_with_animals"]), COLORS["accent"]),
        (t("analysis.kpi.visits"), str(kpis["total_visits"]), t("analysis.kpi.visits_sub"), COLORS["blue"]),
        (t("analysis.kpi.species"), str(kpis["unique_species"]), t("analysis.kpi.species_sub"), COLORS["amber"]),
        (t("analysis.kpi.clips"), str(kpis["total_clips"]), t("analysis.kpi.clips_sub"), COLORS["purple"]),
        (t("analysis.kpi.bg"), f"{kpis['background_pct']:.1f}%", t("analysis.kpi.bg_sub"), COLORS["danger"]),
    )
    for col, (title, value, sub, accent) in enumerate(specs):
        card = make_card(row)
        card.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 6, 0 if col == 4 else 6))

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=12, pady=10)

        bar = ctk.CTkFrame(inner, width=4, height=44, corner_radius=2, fg_color=accent)
        bar.pack(side="left", padx=(0, 10))

        txt = ctk.CTkFrame(inner, fg_color="transparent")
        txt.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(txt, text=title, font=font(11), text_color=COLORS["text_muted"], anchor="w").pack(anchor="w")
        ctk.CTkLabel(txt, text=value, font=font(20, "bold"), text_color=COLORS["text"], anchor="w").pack(anchor="w")
        ctk.CTkLabel(txt, text=sub, font=font(10), text_color=COLORS["text_dim"], anchor="w").pack(anchor="w")


def build_ranking_view(tab, parent) -> None:
    records = load_all_results(tab.results_dir)
    _render_kpi_cards(parent, compute_kpis(records))

    card = make_card(parent)
    card.pack(fill="both", expand=True)

    toolbar = ctk.CTkFrame(card, fg_color="transparent")
    toolbar.pack(fill="x", padx=16, pady=(14, 6))

    ctk.CTkLabel(toolbar, text=t("analysis.ranking.title"), font=font(14, "bold"), text_color=COLORS["text"]).pack(side="left")

    all_label = t("common.all")
    metric_keys = {
        t("analysis.ranking.metric_visits"): "visits_count",
        t("analysis.ranking.metric_presence"): "presence_sec",
        t("analysis.ranking.metric_max"): "max_simultaneous",
    }
    metric_var = tk.StringVar(value=t("analysis.ranking.metric_visits"))
    model_var = tk.StringVar(value=all_label)

    chart_box = ctk.CTkFrame(card, fg_color="transparent")
    chart_box.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    def draw(_val=None):
        sel_model = model_var.get()
        filtered = filter_records(
            load_all_results(tab.results_dir),
            model_filter=None if sel_model == all_label else sel_model,
        )
        ranking = aggregate_species_ranking(filtered)
        if not ranking:
            _show_empty_state(
                chart_box,
                t("analysis.ranking.empty_title"),
                t("analysis.ranking.empty_sub"),
            )
            return

        m_label = metric_var.get()
        m_key = metric_keys.get(m_label, "visits_count")
        top = sorted(ranking, key=lambda x: x[m_key], reverse=True)[:15]
        top.reverse()

        labels = [r["species_pl"] for r in top]
        values = [r[m_key] for r in top]

        fig, ax = plt.subplots(figsize=(9.5, 4.8), facecolor=COLORS["card"])
        style_chart_axes(ax, grid_axis="x")
        bar_colors = [CHART_PALETTE[i % len(CHART_PALETTE)] for i in range(len(labels) - 1, -1, -1)]
        bars = ax.barh(labels, values, color=bar_colors, height=0.62)

        ax.set_xlabel(m_label, color=COLORS["text_muted"], fontsize=10, labelpad=8)
        ax.tick_params(axis="y", colors=COLORS["text"], labelsize=10)

        max_val = max(values) if values else 1
        for bar, val in zip(bars, values):
            txt = f"{val:.1f} s" if m_key == "presence_sec" else str(int(val))
            ax.text(
                bar.get_width() + max_val * 0.018,
                bar.get_y() + bar.get_height() / 2,
                txt,
                va="center",
                color=COLORS["text"],
                fontsize=9,
                fontweight="bold",
            )
        ax.set_xlim(0, max_val * 1.15 if max_val > 0 else 1)
        fig.tight_layout()
        tab.embed_figure(chart_box, fig)

    _make_option_menu(toolbar, list(metric_keys.keys()), metric_var, draw, width=180).pack(side="right")
    ctk.CTkLabel(toolbar, text=t("analysis.ranking.lbl_metric"), font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(12, 6))
    _make_option_menu(toolbar, [all_label] + _unique_models(records), model_var, draw, width=165).pack(side="right")
    ctk.CTkLabel(toolbar, text=t("analysis.ranking.lbl_model"), font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(0, 6))

    draw()


def build_daily_view(tab, parent) -> None:
    records = load_all_results(tab.results_dir)
    dates = _unique_dates(records)
    all_label = t("common.all")

    card = make_card(parent)
    card.pack(fill="both", expand=True)

    toolbar = ctk.CTkFrame(card, fg_color="transparent")
    toolbar.pack(fill="x", padx=16, pady=(14, 6))
    ctk.CTkLabel(toolbar, text=t("analysis.daily.title"), font=font(14, "bold"), text_color=COLORS["text"]).pack(side="left")

    date_var = tk.StringVar(value=dates[0] if dates else "-")
    species_var = tk.StringVar(value=all_label)
    model_var = tk.StringVar(value=all_label)

    chart_box = ctk.CTkFrame(card, fg_color="transparent")
    chart_box.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    def draw(_val=None):
        selected_date = date_var.get()
        if not dates or selected_date == "-":
            _show_empty_state(chart_box, t("analysis.daily.empty_title"), t("analysis.daily.empty_sub"))
            return

        sel_model = model_var.get()
        sel_species = species_var.get()
        filtered = filter_records(
            load_all_results(tab.results_dir),
            model_filter=None if sel_model == all_label else sel_model,
            date_prefix=selected_date,
        )
        hourly = aggregate_hourly(filtered, species_filter=None if sel_species == all_label else sel_species)
        labels = sorted({sp for bucket in hourly.values() for sp in bucket})
        if not labels:
            _show_empty_state(chart_box, t("analysis.daily.no_visits_title"), t("analysis.daily.no_visits_sub", date=selected_date))
            return

        fig, ax = plt.subplots(figsize=(10, 5.2), facecolor=COLORS["card"])
        style_chart_axes(ax, grid_axis="y")
        hours = list(range(24))
        bottom = np.zeros(24)

        for idx, sp in enumerate(labels):
            vals = np.array([hourly[h].get(sp, 0) for h in hours])
            ax.bar(hours, vals, bottom=bottom, label=sp, color=CHART_PALETTE[idx % len(CHART_PALETTE)], width=0.68)
            bottom += vals

        ax.set_title(t("analysis.daily.chart_title", date=selected_date, total=int(bottom.sum())), color=COLORS["text"], fontsize=12, fontweight="bold", pad=12)
        ax.set_xlabel(t("analysis.daily.xlabel"), color=COLORS["text_muted"], labelpad=8)
        ax.set_ylabel(t("analysis.daily.ylabel"), color=COLORS["text_muted"], labelpad=8)
        ax.set_xticks(hours)
        ax.legend(facecolor=COLORS["card_alt"], edgecolor=COLORS["border"], labelcolor=COLORS["text"], fontsize=9, loc="upper right")
        fig.tight_layout()
        tab.embed_figure(chart_box, fig)

    _make_option_menu(toolbar, [all_label] + _unique_models(records), model_var, draw, width=145).pack(side="right")
    ctk.CTkLabel(toolbar, text=t("analysis.ranking.lbl_model"), font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(10, 5))
    _make_option_menu(toolbar, [all_label] + _unique_species(records), species_var, draw, width=175).pack(side="right")
    ctk.CTkLabel(toolbar, text=t("analysis.daily.lbl_species"), font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(10, 5))
    _make_option_menu(toolbar, dates or ["-"], date_var, draw, width=125).pack(side="right")
    ctk.CTkLabel(toolbar, text=t("analysis.daily.lbl_date"), font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(0, 5))

    draw()


def build_monthly_view(tab, parent) -> None:
    records = load_all_results(tab.results_dir)
    all_label = t("common.all")
    months = [all_label] + _unique_months(records)

    card = make_card(parent)
    card.pack(fill="both", expand=True)

    toolbar = ctk.CTkFrame(card, fg_color="transparent")
    toolbar.pack(fill="x", padx=16, pady=(14, 6))
    ctk.CTkLabel(toolbar, text=t("analysis.monthly.title"), font=font(14, "bold"), text_color=COLORS["text"]).pack(side="left")

    month_var = tk.StringVar(value=months[1] if len(months) > 1 else all_label)
    model_var = tk.StringVar(value=all_label)

    chart_box = ctk.CTkFrame(card, fg_color="transparent")
    chart_box.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    def draw(_val=None):
        sel_model = model_var.get()
        filtered = filter_records(
            load_all_results(tab.results_dir),
            model_filter=None if sel_model == all_label else sel_model,
        )
        ym = month_var.get()
        days, daily_map = aggregate_monthly(filtered, None if ym == all_label else ym)
        if not days:
            _show_empty_state(chart_box, t("analysis.monthly.empty_title"), t("analysis.monthly.empty_sub"))
            return

        sp_totals = defaultdict(int)
        for d in days:
            for sp, cnt in daily_map[d].items():
                sp_totals[sp] += cnt
        ranked = [s for s, _ in sorted(sp_totals.items(), key=lambda x: -x[1])]
        other_label = t("analysis.monthly.other_species")
        top_sp, other_sp = ranked[:8], set(ranked[8:])
        groups = list(top_sp) + ([other_label] if other_sp else [])

        fig, ax = plt.subplots(figsize=(10, 5.2), facecolor=COLORS["card"])
        style_chart_axes(ax, grid_axis="y")
        x = np.arange(len(days))
        bottom = np.zeros(len(days))

        for idx, grp in enumerate(groups):
            if grp == other_label:
                vals = np.array([sum(daily_map[d].get(s, 0) for s in other_sp) for d in days])
            else:
                vals = np.array([daily_map[d].get(grp, 0) for d in days])
            ax.bar(x, vals, bottom=bottom, label=grp, color=CHART_PALETTE[idx % len(CHART_PALETTE)], width=0.62)
            bottom += vals

        prefix = t("analysis.monthly.month_prefix", ym=ym) if ym != all_label else t("analysis.monthly.all_days")
        ax.set_title(t("analysis.monthly.chart_title", prefix=prefix, total=int(bottom.sum())), color=COLORS["text"], fontsize=12, fontweight="bold", pad=12)
        ax.set_xlabel(t("analysis.monthly.xlabel"), color=COLORS["text_muted"], labelpad=8)
        ax.set_ylabel(t("analysis.daily.ylabel"), color=COLORS["text_muted"], labelpad=8)
        ax.set_xticks(x)
        ax.set_xticklabels([d[5:] for d in days], rotation=30, ha="right")
        ax.legend(facecolor=COLORS["card_alt"], edgecolor=COLORS["border"], labelcolor=COLORS["text"], fontsize=9, loc="upper right")
        fig.tight_layout()
        tab.embed_figure(chart_box, fig)

    _make_option_menu(toolbar, [all_label] + _unique_models(records), model_var, draw, width=160).pack(side="right")
    ctk.CTkLabel(toolbar, text=t("analysis.ranking.lbl_model"), font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(10, 5))
    _make_option_menu(toolbar, months, month_var, draw, width=140).pack(side="right")
    ctk.CTkLabel(toolbar, text=t("analysis.monthly.lbl_period"), font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(0, 5))

    draw()


def build_heatmap_view(tab, parent) -> None:
    card = make_card(parent)
    card.pack(fill="both", expand=True)

    toolbar = ctk.CTkFrame(card, fg_color="transparent")
    toolbar.pack(fill="x", padx=16, pady=(14, 6))
    ctk.CTkLabel(toolbar, text=t("analysis.heatmap.title"), font=font(14, "bold"), text_color=COLORS["text"]).pack(side="left")

    chart_box = ctk.CTkFrame(card, fg_color="transparent")
    chart_box.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    records = load_all_results(tab.results_dir)
    top_species = [r["species_pl"] for r in aggregate_species_ranking(records)[:12]]
    if not top_species:
        _show_empty_state(chart_box, t("analysis.heatmap.empty_title"), t("analysis.heatmap.empty_sub"))
        return

    hourly = aggregate_hourly(records)
    matrix = np.array([[hourly[h].get(sp, 0) for h in range(24)] for sp in top_species], dtype=int)

    fig, ax = plt.subplots(figsize=(10.2, 5.4), facecolor=COLORS["card"])
    ax.set_facecolor(COLORS["card"])
    im = ax.imshow(matrix, aspect="auto", cmap="YlGn")

    ax.set_xticks(range(24))
    ax.set_xticklabels([f"{h:02d}" for h in range(24)], color=COLORS["text_muted"], fontsize=9)
    ax.set_yticks(range(len(top_species)))
    ax.set_yticklabels(top_species, color=COLORS["text"], fontsize=10)
    ax.set_xlabel(t("analysis.heatmap.xlabel"), color=COLORS["text_muted"], labelpad=8)
    for spine in ax.spines.values():
        spine.set_color(COLORS["border"])

    vmax = matrix.max() if matrix.size else 1
    for r_i in range(len(top_species)):
        for c_i in range(24):
            val = matrix[r_i, c_i]
            if val > 0:
                ax.text(c_i, r_i, str(val), ha="center", va="center", color="#ffffff" if val > vmax * 0.55 else "#0f1419", fontsize=9, fontweight="bold")

    cbar = fig.colorbar(im, ax=ax, pad=0.02)
    cbar.outline.set_edgecolor(COLORS["border"])
    cbar.ax.yaxis.set_tick_params(color=COLORS["text_muted"])
    plt.setp(plt.getp(cbar.ax.axes, "yticklabels"), color=COLORS["text_muted"])
    cbar.set_label(t("analysis.daily.ylabel"), color=COLORS["text_muted"])
    fig.tight_layout()
    tab.embed_figure(chart_box, fig)


def build_clips_view(tab, parent) -> None:
    records = load_all_results(tab.results_dir)
    all_label = t("common.all")
    species_var = tk.StringVar(value=all_label)

    grid = ctk.CTkFrame(parent, fg_color="transparent")
    grid.pack(fill="both", expand=True)
    grid.grid_columnconfigure(0, weight=3)
    grid.grid_columnconfigure(1, weight=2, minsize=380)
    grid.grid_rowconfigure(0, weight=1)

    # Left: clips table card
    left_card = make_card(grid)
    left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 14))

    top = ctk.CTkFrame(left_card, fg_color="transparent")
    top.pack(fill="x", padx=16, pady=(14, 10))
    ctk.CTkLabel(top, text=t("analysis.clips.title"), font=font(14, "bold"), text_color=COLORS["text"]).pack(side="left")

    table_wrap = ctk.CTkFrame(left_card, fg_color=COLORS["input"], corner_radius=8)
    table_wrap.pack(fill="both", expand=True, padx=16, pady=(0, 14))

    tree = ttk.Treeview(table_wrap, columns=("date", "species", "dur", "max_n"), show="headings", style="App.Treeview")
    for col, title, width, anchor in (
        ("date", t("analysis.clips.col_date"), 140, "w"),
        ("species", t("analysis.clips.col_species"), 220, "w"),
        ("dur", t("analysis.clips.col_dur"), 68, "center"),
        ("max_n", t("analysis.clips.col_max"), 52, "center"),
    ):
        tree.heading(col, text=title)
        tree.column(col, width=width, anchor=anchor)

    scroll = ttk.Scrollbar(table_wrap, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
    scroll.pack(side="right", fill="y", pady=4, padx=(0, 4))

    # Right: preview card
    right_card = make_card(grid)
    right_card.grid(row=0, column=1, sticky="nsew")

    ctk.CTkLabel(right_card, text=t("analysis.clips.preview_title"), font=font(14, "bold"), text_color=COLORS["text"]).pack(
        anchor="w", padx=16, pady=(14, 10)
    )

    thumb_frame = ctk.CTkFrame(right_card, fg_color="#0b1015", corner_radius=10, height=240)
    thumb_frame.pack(fill="x", padx=16, pady=(0, 14))
    thumb_frame.pack_propagate(False)

    lbl_thumb = ctk.CTkLabel(
        thumb_frame, text=t("analysis.clips.thumb_placeholder"),
        font=font(12), text_color=COLORS["text_dim"],
    )
    lbl_thumb.place(relx=0.5, rely=0.5, anchor="center")

    info_box = ctk.CTkFrame(right_card, fg_color=COLORS["input"], corner_radius=8)
    info_box.pack(fill="x", padx=16, pady=(0, 14))
    lbl_info = ctk.CTkLabel(
        info_box, text=t("analysis.clips.no_selection"), font=font(12),
        text_color=COLORS["text_soft"], justify="left", anchor="w", wraplength=320,
    )
    lbl_info.pack(fill="x", padx=12, pady=12)

    state = {"rows": [], "selected": None, "img": None}

    def play_selected():
        meta = state["selected"]
        if meta and meta.get("clip_path"):
            tab.app.open_and_play_video(meta["clip_path"])

    def reveal_selected():
        meta = state["selected"]
        if not meta:
            return
        target = meta.get("clip_path") or meta.get("thumbnail_path")
        if target and os.path.exists(target):
            abs_path = os.path.abspath(target)
            if os.name == "nt":
                subprocess.Popen(["explorer", "/select,", abs_path])
            else:
                os.startfile(os.path.dirname(abs_path))

    btn_row = ctk.CTkFrame(right_card, fg_color="transparent")
    btn_row.pack(fill="x", padx=16, pady=(0, 16))
    btn_play = make_primary_button(btn_row, t("analysis.clips.btn_play"), play_selected, state="disabled")
    btn_play.pack(side="left", fill="x", expand=True, padx=(0, 8))
    btn_reveal = make_secondary_button(btn_row, t("analysis.clips.btn_reveal"), reveal_selected, state="disabled", height=36)
    btn_reveal.pack(side="left")

    def populate(_val=None):
        tree.delete(*tree.get_children())
        state["rows"].clear()
        state["selected"] = None
        btn_play.configure(state="disabled")
        btn_reveal.configure(state="disabled")

        sp_filter = species_var.get()
        for rec in load_all_results(tab.results_dir):
            for clip in rec.get("clips", []):
                sp_present = clip.get("species_present", [])
                if sp_filter != all_label and sp_filter not in sp_present:
                    continue
                meta = dict(clip, _recorded_at=rec.get("recorded_at", ""), _video_name=rec.get("video_name", ""))
                idx = len(state["rows"])
                state["rows"].append(meta)
                tree.insert(
                    "", tk.END, iid=str(idx),
                    values=(
                        meta["_recorded_at"],
                        ", ".join(sp_present) if sp_present else t("common.animal"),
                        f"{clip.get('duration_sec', 0):.1f} s",
                        clip.get("max_animals", 1),
                    ),
                )

    def on_select(_event):
        sel = tree.selection()
        if not sel:
            return
        meta = state["rows"][int(sel[0])]
        state["selected"] = meta

        clip_path = meta.get("clip_path", "")
        thumb_path = meta.get("thumbnail_path", "")
        has_clip = bool(clip_path and os.path.exists(clip_path))
        has_thumb = bool(thumb_path and os.path.exists(thumb_path))

        btn_play.configure(state="normal" if has_clip else "disabled")
        btn_reveal.configure(state="normal" if (has_clip or has_thumb) else "disabled")

        lbl_info.configure(text=t(
            "analysis.clips.info",
            video=meta.get("_video_name", "-"),
            date=meta.get("_recorded_at", "-"),
            start=meta.get("start_sec", 0),
            end=meta.get("end_sec", 0),
            dur=meta.get("duration_sec", 0),
            species=", ".join(meta.get("species_present", [])),
            max_n=meta.get("max_animals", 1),
        ))

        if has_thumb:
            try:
                pil_img = Image.open(thumb_path)
                pil_img.thumbnail((360, 224), Image.Resampling.LANCZOS)
                ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=pil_img.size)
                state["img"] = ctk_img
                lbl_thumb.configure(image=ctk_img, text="")
                return
            except Exception:
                pass
        lbl_thumb.configure(image=None, text=t("analysis.clips.no_thumb"))

    _make_option_menu(top, [all_label] + _unique_species(records), species_var, populate, width=190).pack(side="right")
    ctk.CTkLabel(top, text=t("analysis.daily.lbl_species"), font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(0, 6))

    tree.bind("<<TreeviewSelect>>", on_select)
    populate()


def build_files_view(tab, parent) -> None:
    grid = ctk.CTkFrame(parent, fg_color="transparent")
    grid.pack(fill="both", expand=True)
    grid.grid_columnconfigure(0, weight=0, minsize=300)
    grid.grid_columnconfigure(1, weight=1)
    grid.grid_rowconfigure(0, weight=1)

    # Left: JSON file list
    left_card = make_card(grid, width=300)
    left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
    left_card.grid_propagate(False)

    ctk.CTkLabel(left_card, text=t("analysis.files.title"), font=font(14, "bold"), text_color=COLORS["text"]).pack(
        anchor="w", padx=14, pady=(14, 10)
    )

    scroll_list = ctk.CTkScrollableFrame(
        left_card, fg_color=COLORS["input"], corner_radius=8,
        scrollbar_button_color=COLORS["neutral"],
        scrollbar_button_hover_color=COLORS["neutral_hover"],
    )
    scroll_list.pack(fill="both", expand=True, padx=14, pady=(0, 14))

    # Right: details card
    right_card = make_card(grid)
    right_card.grid(row=0, column=1, sticky="nsew")

    info = ctk.CTkFrame(right_card, fg_color="transparent")
    info.pack(fill="x", padx=18, pady=(16, 10))

    lbl_video = ctk.CTkLabel(info, text=t("analysis.files.select_prompt"), font=font(15, "bold"), text_color=COLORS["text"], anchor="w")
    lbl_video.pack(anchor="w")
    lbl_meta = ctk.CTkLabel(info, text="", font=font(11), text_color=COLORS["text_muted"], anchor="w")
    lbl_meta.pack(anchor="w", pady=(4, 0))
    lbl_activity = ctk.CTkLabel(info, text="", font=font(12, "bold"), text_color=COLORS["accent"], anchor="w")
    lbl_activity.pack(anchor="w", pady=(6, 0))

    table_wrap = ctk.CTkFrame(right_card, fg_color=COLORS["input"], corner_radius=8)
    table_wrap.pack(fill="both", expand=True, padx=18, pady=(6, 16))

    cols = ("species_pl", "species_sci", "visits", "max_sim", "presence", "avg_conf")
    tree = ttk.Treeview(table_wrap, columns=cols, show="headings", style="App.Treeview")
    for col, title, width, anchor in (
        ("species_pl", t("analysis.files.col_species"), 170, "w"),
        ("species_sci", t("analysis.files.col_sci"), 150, "w"),
        ("visits", t("analysis.files.col_visits"), 65, "center"),
        ("max_sim", t("analysis.files.col_max_sim"), 80, "center"),
        ("presence", t("analysis.files.col_presence"), 80, "center"),
        ("avg_conf", t("analysis.files.col_conf"), 85, "center"),
    ):
        tree.heading(col, text=title)
        tree.column(col, width=width, anchor=anchor)

    scroll = ttk.Scrollbar(table_wrap, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
    scroll.pack(side="right", fill="y", pady=4, padx=(0, 4))

    file_btns = []

    def select_file(fname: str):
        for name, btn in file_btns:
            is_sel = name == fname
            btn.configure(
                fg_color=COLORS["accent"] if is_sel else "transparent",
                text_color="#ffffff" if is_sel else COLORS["text_soft"],
                font=font(11, "bold" if is_sel else "normal"),
            )

        path = os.path.join(tab.results_dir, fname)
        data = load_result_json(path)
        if not data:
            messagebox.showerror(t("common.error"), t("analysis.files.err_load", path=path))
            return

        lbl_video.configure(text=data.get("video_name", fname))
        sp_mod = data.get("species_model") or t("common.none")
        lbl_meta.configure(
            text=t("analysis.files.meta", date=data.get("recorded_at", "-"), model=data.get("model_used", "-"), classifier=sp_mod)
        )

        dur, act = float(data.get("duration_sec", 0.0)), float(data.get("active_sec", 0.0))
        n_clips = len(data.get("clips", []))
        if dur > 0:
            bg_pct = max(0.0, (dur - act) / dur * 100.0)
            lbl_activity.configure(
                text=t("analysis.files.activity_full", visits=data.get("total_visits", 0), act=act, dur=dur, bg=bg_pct, clips=n_clips)
            )
        else:
            lbl_activity.configure(text=t("analysis.files.activity_short", visits=data.get("total_visits", 0), clips=n_clips))

        tree.delete(*tree.get_children())
        for s in data.get("species_summary", []):
            tree.insert(
                "", tk.END,
                values=(
                    s.get("species_pl", "-"),
                    s.get("species_sci", "-"),
                    s.get("visits_count", 0),
                    s.get("max_simultaneous", 0),
                    f"{s.get('presence_sec', 0.0):.1f} s",
                    f"{s.get('avg_confidence', 0.0) * 100:.1f}%",
                ),
            )

    files = sorted((f for f in os.listdir(tab.results_dir) if f.endswith(".json")), reverse=True) if os.path.isdir(tab.results_dir) else []
    if not files:
        ctk.CTkLabel(scroll_list, text=t("analysis.files.empty"), font=font(11), text_color=COLORS["text_dim"]).pack(pady=30)
    else:
        for fname in files:
            btn = ctk.CTkButton(
                scroll_list,
                text=fname,
                anchor="w",
                height=32,
                corner_radius=6,
                font=font(11),
                fg_color="transparent",
                hover_color=COLORS["neutral"],
                text_color=COLORS["text_soft"],
                command=lambda n=fname: select_file(n),
            )
            btn.pack(fill="x", pady=2, padx=2)
            file_btns.append((fname, btn))
