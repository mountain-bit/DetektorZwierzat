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
        ("Przeanalizowane filmy", str(kpis["total_videos"]), f"{kpis['videos_with_animals']} ze zwierzętami", COLORS["accent"]),
        ("Łączna liczba wizyt", str(kpis["total_visits"]), "unikalne przyloty", COLORS["blue"]),
        ("Rozpoznane gatunki", str(kpis["unique_species"]), "w tym folderze", COLORS["amber"]),
        ("Wycięte klipy", str(kpis["total_clips"]), "zapisane fragmenty", COLORS["purple"]),
        ("Odrzucone tło", f"{kpis['background_pct']:.1f}%", "pominięty pusty czas", COLORS["danger"]),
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

    ctk.CTkLabel(toolbar, text="Ranking gatunków", font=font(14, "bold"), text_color=COLORS["text"]).pack(side="left")

    metric_var = tk.StringVar(value="Liczba wizyt")
    model_var = tk.StringVar(value="(Wszystkie)")

    chart_box = ctk.CTkFrame(card, fg_color="transparent")
    chart_box.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    metric_keys = {
        "Liczba wizyt": "visits_count",
        "Czas obecności (s)": "presence_sec",
        "Max jednocześnie": "max_simultaneous",
    }

    def draw(_val=None):
        filtered = filter_records(load_all_results(tab.results_dir), model_filter=model_var.get())
        ranking = aggregate_species_ranking(filtered)
        if not ranking:
            _show_empty_state(
                chart_box,
                "Brak wyników do wyświetlenia",
                "Przejdź do zakładki Analiza wsadowa, dodaj nagrania i uruchom analizę, aby zobaczyć statystyki gatunków.",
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
    ctk.CTkLabel(toolbar, text="Metryka:", font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(12, 6))
    _make_option_menu(toolbar, ["(Wszystkie)"] + _unique_models(records), model_var, draw, width=165).pack(side="right")
    ctk.CTkLabel(toolbar, text="Model:", font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(0, 6))

    draw()


def build_daily_view(tab, parent) -> None:
    records = load_all_results(tab.results_dir)
    dates = _unique_dates(records)

    card = make_card(parent)
    card.pack(fill="both", expand=True)

    toolbar = ctk.CTkFrame(card, fg_color="transparent")
    toolbar.pack(fill="x", padx=16, pady=(14, 6))
    ctk.CTkLabel(toolbar, text="Aktywność godzinowa (0-23)", font=font(14, "bold"), text_color=COLORS["text"]).pack(side="left")

    date_var = tk.StringVar(value=dates[0] if dates else "-")
    species_var = tk.StringVar(value="(Wszystkie)")
    model_var = tk.StringVar(value="(Wszystkie)")

    chart_box = ctk.CTkFrame(card, fg_color="transparent")
    chart_box.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    def draw(_val=None):
        selected_date = date_var.get()
        if not dates or selected_date == "-":
            _show_empty_state(chart_box, "Brak danych dziennych", "Po przeanalizowaniu nagrań pojawi się tu rozkład wizyt według godzin.")
            return

        filtered = filter_records(load_all_results(tab.results_dir), model_filter=model_var.get(), date_prefix=selected_date)
        hourly = aggregate_hourly(filtered, species_filter=species_var.get())
        labels = sorted({sp for bucket in hourly.values() for sp in bucket})
        if not labels:
            _show_empty_state(chart_box, "Brak wizyt dla wybranych filtrów", f"Nie odnotowano aktywności zwierząt dnia {selected_date}.")
            return

        fig, ax = plt.subplots(figsize=(10, 5.2), facecolor=COLORS["card"])
        style_chart_axes(ax, grid_axis="y")
        hours = list(range(24))
        bottom = np.zeros(24)

        for idx, sp in enumerate(labels):
            vals = np.array([hourly[h].get(sp, 0) for h in hours])
            ax.bar(hours, vals, bottom=bottom, label=sp, color=CHART_PALETTE[idx % len(CHART_PALETTE)], width=0.68)
            bottom += vals

        ax.set_title(f"{selected_date}  |  Łącznie {int(bottom.sum())} wizyt", color=COLORS["text"], fontsize=12, fontweight="bold", pad=12)
        ax.set_xlabel("Godzina", color=COLORS["text_muted"], labelpad=8)
        ax.set_ylabel("Liczba wizyt", color=COLORS["text_muted"], labelpad=8)
        ax.set_xticks(hours)
        ax.legend(facecolor=COLORS["card_alt"], edgecolor=COLORS["border"], labelcolor=COLORS["text"], fontsize=9, loc="upper right")
        fig.tight_layout()
        tab.embed_figure(chart_box, fig)

    _make_option_menu(toolbar, ["(Wszystkie)"] + _unique_models(records), model_var, draw, width=145).pack(side="right")
    ctk.CTkLabel(toolbar, text="Model:", font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(10, 5))
    _make_option_menu(toolbar, ["(Wszystkie)"] + _unique_species(records), species_var, draw, width=175).pack(side="right")
    ctk.CTkLabel(toolbar, text="Gatunek:", font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(10, 5))
    _make_option_menu(toolbar, dates or ["-"], date_var, draw, width=125).pack(side="right")
    ctk.CTkLabel(toolbar, text="Data:", font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(0, 5))

    draw()


def build_monthly_view(tab, parent) -> None:
    records = load_all_results(tab.results_dir)
    months = ["(Wszystkie)"] + _unique_months(records)

    card = make_card(parent)
    card.pack(fill="both", expand=True)

    toolbar = ctk.CTkFrame(card, fg_color="transparent")
    toolbar.pack(fill="x", padx=16, pady=(14, 6))
    ctk.CTkLabel(toolbar, text="Trend dzienny i miesięczny", font=font(14, "bold"), text_color=COLORS["text"]).pack(side="left")

    month_var = tk.StringVar(value=months[1] if len(months) > 1 else "(Wszystkie)")
    model_var = tk.StringVar(value="(Wszystkie)")

    chart_box = ctk.CTkFrame(card, fg_color="transparent")
    chart_box.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    def draw(_val=None):
        filtered = filter_records(load_all_results(tab.results_dir), model_filter=model_var.get())
        ym = month_var.get()
        days, daily_map = aggregate_monthly(filtered, ym)
        if not days:
            _show_empty_state(chart_box, "Brak danych dla wybranego okresu", "Wybierz inny miesiąc lub przeanalizuj więcej nagrań.")
            return

        sp_totals = defaultdict(int)
        for d in days:
            for sp, cnt in daily_map[d].items():
                sp_totals[sp] += cnt
        ranked = [s for s, _ in sorted(sp_totals.items(), key=lambda x: -x[1])]
        top_sp, other_sp = ranked[:8], set(ranked[8:])
        groups = list(top_sp) + (["Inne gatunki"] if other_sp else [])

        fig, ax = plt.subplots(figsize=(10, 5.2), facecolor=COLORS["card"])
        style_chart_axes(ax, grid_axis="y")
        x = np.arange(len(days))
        bottom = np.zeros(len(days))

        for idx, grp in enumerate(groups):
            if grp == "Inne gatunki":
                vals = np.array([sum(daily_map[d].get(s, 0) for s in other_sp) for d in days])
            else:
                vals = np.array([daily_map[d].get(grp, 0) for d in days])
            ax.bar(x, vals, bottom=bottom, label=grp, color=CHART_PALETTE[idx % len(CHART_PALETTE)], width=0.62)
            bottom += vals

        suffix = f"Miesiąc {ym}" if ym != "(Wszystkie)" else "Wszystkie dni"
        ax.set_title(f"{suffix}  |  Łącznie {int(bottom.sum())} wizyt", color=COLORS["text"], fontsize=12, fontweight="bold", pad=12)
        ax.set_xlabel("Data", color=COLORS["text_muted"], labelpad=8)
        ax.set_ylabel("Liczba wizyt", color=COLORS["text_muted"], labelpad=8)
        ax.set_xticks(x)
        ax.set_xticklabels([d[5:] for d in days], rotation=30, ha="right")
        ax.legend(facecolor=COLORS["card_alt"], edgecolor=COLORS["border"], labelcolor=COLORS["text"], fontsize=9, loc="upper right")
        fig.tight_layout()
        tab.embed_figure(chart_box, fig)

    _make_option_menu(toolbar, ["(Wszystkie)"] + _unique_models(records), model_var, draw, width=160).pack(side="right")
    ctk.CTkLabel(toolbar, text="Model:", font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(10, 5))
    _make_option_menu(toolbar, months, month_var, draw, width=140).pack(side="right")
    ctk.CTkLabel(toolbar, text="Okres:", font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(0, 5))

    draw()


def build_heatmap_view(tab, parent) -> None:
    card = make_card(parent)
    card.pack(fill="both", expand=True)

    toolbar = ctk.CTkFrame(card, fg_color="transparent")
    toolbar.pack(fill="x", padx=16, pady=(14, 6))
    ctk.CTkLabel(toolbar, text="Heatmapa aktywności (godzina i gatunek)", font=font(14, "bold"), text_color=COLORS["text"]).pack(side="left")

    chart_box = ctk.CTkFrame(card, fg_color="transparent")
    chart_box.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    records = load_all_results(tab.results_dir)
    top_species = [r["species_pl"] for r in aggregate_species_ranking(records)[:12]]
    if not top_species:
        _show_empty_state(chart_box, "Brak danych do heatmapy", "Mapa aktywności godzinowej pojawi się po przeanalizowaniu nagrań.")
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
    ax.set_xlabel("Godzina doby", color=COLORS["text_muted"], labelpad=8)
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
    cbar.set_label("Liczba wizyt", color=COLORS["text_muted"])
    fig.tight_layout()
    tab.embed_figure(chart_box, fig)


def build_clips_view(tab, parent) -> None:
    records = load_all_results(tab.results_dir)
    species_var = tk.StringVar(value="(Wszystkie)")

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
    ctk.CTkLabel(top, text="Wycięte klipy", font=font(14, "bold"), text_color=COLORS["text"]).pack(side="left")

    table_wrap = ctk.CTkFrame(left_card, fg_color=COLORS["input"], corner_radius=8)
    table_wrap.pack(fill="both", expand=True, padx=16, pady=(0, 14))

    tree = ttk.Treeview(table_wrap, columns=("date", "species", "dur", "max_n"), show="headings", style="App.Treeview")
    for col, title, width, anchor in (
        ("date", "Data nagrania", 140, "w"),
        ("species", "Gatunki w klipie", 220, "w"),
        ("dur", "Czas", 68, "center"),
        ("max_n", "Max", 52, "center"),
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

    ctk.CTkLabel(right_card, text="Podgląd klipu", font=font(14, "bold"), text_color=COLORS["text"]).pack(
        anchor="w", padx=16, pady=(14, 10)
    )

    thumb_frame = ctk.CTkFrame(right_card, fg_color="#0b1015", corner_radius=10, height=240)
    thumb_frame.pack(fill="x", padx=16, pady=(0, 14))
    thumb_frame.pack_propagate(False)

    lbl_thumb = ctk.CTkLabel(
        thumb_frame, text="Wybierz klip z listy, aby zobaczyć zdjęcie",
        font=font(12), text_color=COLORS["text_dim"],
    )
    lbl_thumb.place(relx=0.5, rely=0.5, anchor="center")

    info_box = ctk.CTkFrame(right_card, fg_color=COLORS["input"], corner_radius=8)
    info_box.pack(fill="x", padx=16, pady=(0, 14))
    lbl_info = ctk.CTkLabel(
        info_box, text="Brak wybranego klipu.", font=font(12),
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
    btn_play = make_primary_button(btn_row, "Odtwórz w odtwarzaczu", play_selected, state="disabled")
    btn_play.pack(side="left", fill="x", expand=True, padx=(0, 8))
    btn_reveal = make_secondary_button(btn_row, "Pokaż w folderze", reveal_selected, state="disabled", height=36)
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
                if sp_filter != "(Wszystkie)" and sp_filter not in sp_present:
                    continue
                meta = dict(clip, _recorded_at=rec.get("recorded_at", ""), _video_name=rec.get("video_name", ""))
                idx = len(state["rows"])
                state["rows"].append(meta)
                tree.insert(
                    "", tk.END, iid=str(idx),
                    values=(
                        meta["_recorded_at"],
                        ", ".join(sp_present) if sp_present else "Zwierzę",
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

        lbl_info.configure(text=(
            f"Film źródłowy: {meta.get('_video_name', '-')}\n"
            f"Data nagrania: {meta.get('_recorded_at', '-')}\n"
            f"Fragment: {meta.get('start_sec', 0):.1f} s - {meta.get('end_sec', 0):.1f} s ({meta.get('duration_sec', 0):.1f} s)\n"
            f"Gatunki: {', '.join(meta.get('species_present', []))}\n"
            f"Max osobników naraz: {meta.get('max_animals', 1)}"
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
        lbl_thumb.configure(image=None, text="Brak zapisanej miniaturki")

    _make_option_menu(top, ["(Wszystkie)"] + _unique_species(records), species_var, populate, width=190).pack(side="right")
    ctk.CTkLabel(top, text="Gatunek:", font=font(11), text_color=COLORS["text_muted"]).pack(side="right", padx=(0, 6))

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

    ctk.CTkLabel(left_card, text="Pliki wyników JSON", font=font(14, "bold"), text_color=COLORS["text"]).pack(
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

    lbl_video = ctk.CTkLabel(info, text="Wybierz plik z listy po lewej", font=font(15, "bold"), text_color=COLORS["text"], anchor="w")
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
        ("species_pl", "Gatunek / Zwierzę", 170, "w"),
        ("species_sci", "Nazwa łacińska", 150, "w"),
        ("visits", "Wizyty", 65, "center"),
        ("max_sim", "Max naraz", 80, "center"),
        ("presence", "Czas (s)", 80, "center"),
        ("avg_conf", "Pewność", 85, "center"),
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
            messagebox.showerror("Błąd", f"Nie można wczytać pliku: {path}")
            return

        lbl_video.configure(text=data.get("video_name", fname))
        sp_mod = data.get("species_model") or "brak"
        lbl_meta.configure(
            text=f"Data: {data.get('recorded_at', '-')}  |  Detektor: {data.get('model_used', '-')}  |  Klasyfikator: {sp_mod}"
        )

        dur, act = float(data.get("duration_sec", 0.0)), float(data.get("active_sec", 0.0))
        n_clips = len(data.get("clips", []))
        if dur > 0:
            bg_pct = max(0.0, (dur - act) / dur * 100.0)
            lbl_activity.configure(
                text=f"Wizyty: {data.get('total_visits', 0)}  |  Aktywność: {act:.1f} s / {dur:.1f} s (tło: {bg_pct:.1f}%)  |  Klipy: {n_clips}"
            )
        else:
            lbl_activity.configure(text=f"Wizyty: {data.get('total_visits', 0)}  |  Klipy: {n_clips}")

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
        ctk.CTkLabel(scroll_list, text="Brak plików JSON w folderze.", font=font(11), text_color=COLORS["text_dim"]).pack(pady=30)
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
