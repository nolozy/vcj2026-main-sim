"""
VCJ 2026 Split2 Main Stage シミュレーション
- 8チームによる総当たり（シングルラウンドロビン、BO3）
- 上位2チームがオフライン大会へ直接進出
- 3〜6位がSeason Finalsプレーオフへ進出
- 7〜8位は敗退
- タイブレーク: 公式ルール 11.7 に準拠
  2チーム: H2H勝利 → H2H MAP差 → H2H RND差 → 全体MAP差 → 全体RND差
  3チーム: H2H勝利 → (循環時) 全体MAP差 → 全体RND差 → BO1
  4チーム以上: H2H勝利 → H2H MAP差 → H2H RND差 → 全体MAP差 → 全体RND差
"""

import io
import streamlit as st
import pandas as pd
import json
import os
import random
import seaborn as sns
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

try:
    import japanize_matplotlib
except ImportError:
    pass

# 日本語フォント設定（Windows 環境対応）
import matplotlib.font_manager as _fm
_jp_fonts = ['Yu Gothic', 'Meiryo', 'MS Gothic', 'IPAGothic', 'Noto Sans CJK JP']
for _f in _jp_fonts:
    if any(_f.lower() in _font.name.lower() for _font in _fm.fontManager.ttflist):
        matplotlib.rcParams['font.family'] = _f
        break

# ============================================================
# 定数・スケジュール定義
# ============================================================

TEAMS = [
    'REJECT',
    'QT DIG∞',
    'RIDDLE ORDER',
    'FENNEL',
    'IGZIST',
    'CREST GAMING Zst',
    'Insomnia',
    'AGELITE',
]

SCHEDULE = [
    # ----- Week 1 -----
    {'id': 'W1-1',  'week': 1, 'team1': 'CREST GAMING Zst', 'team2': 'IGZIST'},
    {'id': 'W1-2',  'week': 1, 'team1': 'AGELITE',          'team2': 'FENNEL'},
    {'id': 'W1-3',  'week': 1, 'team1': 'QT DIG∞',          'team2': 'RIDDLE ORDER'},
    {'id': 'W1-4',  'week': 1, 'team1': 'Insomnia',         'team2': 'REJECT'},
    {'id': 'W1-5',  'week': 1, 'team1': 'CREST GAMING Zst', 'team2': 'FENNEL'},
    {'id': 'W1-6',  'week': 1, 'team1': 'IGZIST',           'team2': 'RIDDLE ORDER'},
    # ----- Week 2 -----
    {'id': 'W2-1',  'week': 2, 'team1': 'AGELITE',          'team2': 'REJECT'},
    {'id': 'W2-2',  'week': 2, 'team1': 'QT DIG∞',          'team2': 'Insomnia'},
    {'id': 'W2-3',  'week': 2, 'team1': 'FENNEL',           'team2': 'REJECT'},
    {'id': 'W2-4',  'week': 2, 'team1': 'CREST GAMING Zst', 'team2': 'RIDDLE ORDER'},
    {'id': 'W2-5',  'week': 2, 'team1': 'IGZIST',           'team2': 'Insomnia'},
    {'id': 'W2-6',  'week': 2, 'team1': 'AGELITE',          'team2': 'QT DIG∞'},
    # ----- Week 3 -----
    {'id': 'W3-1',  'week': 3, 'team1': 'RIDDLE ORDER',     'team2': 'Insomnia'},
    {'id': 'W3-2',  'week': 3, 'team1': 'CREST GAMING Zst', 'team2': 'REJECT'},
    {'id': 'W3-3',  'week': 3, 'team1': 'FENNEL',           'team2': 'QT DIG∞'},
    {'id': 'W3-4',  'week': 3, 'team1': 'IGZIST',           'team2': 'AGELITE'},
    # ----- Week 4 -----
    {'id': 'W4-1',  'week': 4, 'team1': 'REJECT',           'team2': 'QT DIG∞'},
    {'id': 'W4-2',  'week': 4, 'team1': 'CREST GAMING Zst', 'team2': 'Insomnia'},
    {'id': 'W4-3',  'week': 4, 'team1': 'RIDDLE ORDER',     'team2': 'AGELITE'},
    {'id': 'W4-4',  'week': 4, 'team1': 'FENNEL',           'team2': 'IGZIST'},
    {'id': 'W4-5',  'week': 4, 'team1': 'CREST GAMING Zst', 'team2': 'QT DIG∞'},
    {'id': 'W4-6',  'week': 4, 'team1': 'Insomnia',         'team2': 'AGELITE'},
    {'id': 'W4-7',  'week': 4, 'team1': 'REJECT',           'team2': 'IGZIST'},
    {'id': 'W4-8',  'week': 4, 'team1': 'RIDDLE ORDER',     'team2': 'FENNEL'},
    {'id': 'W4-9',  'week': 4, 'team1': 'CREST GAMING Zst', 'team2': 'AGELITE'},
    {'id': 'W4-10', 'week': 4, 'team1': 'QT DIG∞',          'team2': 'IGZIST'},
    {'id': 'W4-11', 'week': 4, 'team1': 'REJECT',           'team2': 'RIDDLE ORDER'},
    {'id': 'W4-12', 'week': 4, 'team1': 'Insomnia',         'team2': 'FENNEL'},
]

N_DIRECT  = 2   # オフライン直通
N_PLAYOFF = 6   # ここまでがプレーオフ進出（3〜6位）

RESULTS_FILE = 'vcj2026_main_results.json'


# ============================================================
# 結果の保存・読み込み
# ============================================================

def load_results() -> dict:
    if os.path.exists(RESULTS_FILE):
        with open(RESULTS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_results(results: dict):
    with open(RESULTS_FILE, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)


# ============================================================
# シミュレーションロジック
# ============================================================

def sim_one_map(is_winner: bool) -> int:
    """1マップのラウンド数（OT 15%）"""
    if random.random() < 0.15:
        return 14 if is_winner else 12
    return 13 if is_winner else random.randint(0, 11)


def sim_match() -> dict:
    """BO3 の試合結果をランダム生成（勝者視点）"""
    if random.random() < 0.5:  # 2-0
        rw = sim_one_map(True)  + sim_one_map(True)
        rl = sim_one_map(False) + sim_one_map(False)
        return {'map_w': 2, 'map_l': 0, 'rnd_w': rw, 'rnd_l': rl}
    else:  # 2-1
        rw = sim_one_map(True)  + sim_one_map(True)  + sim_one_map(False)
        rl = sim_one_map(False) + sim_one_map(False) + sim_one_map(True)
        return {'map_w': 2, 'map_l': 1, 'rnd_w': rw, 'rnd_l': rl}


def blank_stats() -> dict:
    return {t: {'wins': 0, 'losses': 0, 'map_w': 0, 'map_l': 0,
                'rnd_w': 0, 'rnd_l': 0} for t in TEAMS}


def blank_h2h() -> dict:
    return {t1: {t2: 0 for t2 in TEAMS if t1 != t2} for t1 in TEAMS}


def blank_h2h_maps() -> dict:
    return {t1: {t2: [0, 0] for t2 in TEAMS if t1 != t2} for t1 in TEAMS}


def blank_h2h_rounds() -> dict:
    return {t1: {t2: [0, 0] for t2 in TEAMS if t1 != t2} for t1 in TEAMS}


def apply_result(stats, h2h, h2h_maps, h2h_rounds,
                 winner: str, loser: str,
                 mw: int, ml: int, rw: int, rl: int):
    sw = stats[winner]
    sw['wins']  += 1; sw['map_w'] += mw; sw['map_l'] += ml
    sw['rnd_w'] += rw; sw['rnd_l'] += rl

    sl = stats[loser]
    sl['losses'] += 1; sl['map_w'] += ml; sl['map_l'] += mw
    sl['rnd_w']  += rl; sl['rnd_l'] += rw

    h2h[winner][loser] += 1

    h2h_maps[winner][loser][0] += mw
    h2h_maps[winner][loser][1] += ml
    h2h_maps[loser][winner][0] += ml
    h2h_maps[loser][winner][1] += mw

    h2h_rounds[winner][loser][0] += rw
    h2h_rounds[winner][loser][1] += rl
    h2h_rounds[loser][winner][0] += rl
    h2h_rounds[loser][winner][1] += rw


# ============================================================
# タイブレーカー（公式ルール 11.7 準拠）
# ============================================================

def _binary_split(tied: list, key_fn) -> tuple:
    vals  = {t: key_fn(t) for t in tied}
    max_v = max(vals.values())
    upper = [t for t in tied if vals[t] == max_v]
    lower = [t for t in tied if vals[t] != max_v]
    if not lower:
        return None, None
    return upper, lower


def _split_and_resolve(tied, key_fn, stats, h2h, h2h_maps, h2h_rounds):
    upper, lower = _binary_split(tied, key_fn)
    if upper is None:
        return None, False
    return (
        _resolve_group(upper, stats, h2h, h2h_maps, h2h_rounds) +
        _resolve_group(lower, stats, h2h, h2h_maps, h2h_rounds)
    ), True


def _resolve_group(tied: list, stats, h2h, h2h_maps, h2h_rounds) -> list:
    if len(tied) <= 1:
        return tied
    if len(tied) == 2:
        return _resolve_two(tied[0], tied[1], stats, h2h, h2h_maps, h2h_rounds)
    if len(tied) == 3:
        return _resolve_three(tied, stats, h2h, h2h_maps, h2h_rounds)
    return _resolve_four_plus(tied, stats, h2h, h2h_maps, h2h_rounds)


def _resolve_two(a, b, stats, h2h, h2h_maps, h2h_rounds) -> list:
    # (1) H2H 試合勝利
    d = h2h[a].get(b, 0) - h2h[b].get(a, 0)
    if d: return [a, b] if d > 0 else [b, a]
    # (2) H2H MAP差
    d = (h2h_maps[a][b][0] - h2h_maps[a][b][1]) - (h2h_maps[b][a][0] - h2h_maps[b][a][1])
    if d: return [a, b] if d > 0 else [b, a]
    # (3) H2H RND差
    d = (h2h_rounds[a][b][0] - h2h_rounds[a][b][1]) - (h2h_rounds[b][a][0] - h2h_rounds[b][a][1])
    if d: return [a, b] if d > 0 else [b, a]
    # (4) 全体 MAP差
    d = (stats[a]['map_w'] - stats[a]['map_l']) - (stats[b]['map_w'] - stats[b]['map_l'])
    if d: return [a, b] if d > 0 else [b, a]
    # (5) 全体 RND差
    d = (stats[a]['rnd_w'] - stats[a]['rnd_l']) - (stats[b]['rnd_w'] - stats[b]['rnd_l'])
    return [a, b] if d >= 0 else [b, a]


def _resolve_three(tied: list, stats, h2h, h2h_maps, h2h_rounds) -> list:
    # (1) H2H 勝利でバイナリ分割
    res, split = _split_and_resolve(
        tied,
        lambda t: sum(h2h[t].get(o, 0) for o in tied if o != t),
        stats, h2h, h2h_maps, h2h_rounds
    )
    if split:
        return res
    # 全員1-1（循環）→ 全体MAP差へ
    res, split = _split_and_resolve(
        tied, lambda t: stats[t]['map_w'] - stats[t]['map_l'],
        stats, h2h, h2h_maps, h2h_rounds
    )
    if split:
        return res
    # 全体 RND差
    res, split = _split_and_resolve(
        tied, lambda t: stats[t]['rnd_w'] - stats[t]['rnd_l'],
        stats, h2h, h2h_maps, h2h_rounds
    )
    if split:
        return res
    # BO1 → ランダム
    return random.sample(tied, len(tied))


def _resolve_four_plus(tied: list, stats, h2h, h2h_maps, h2h_rounds) -> list:
    criteria = [
        lambda t: sum(h2h[t].get(o, 0) for o in tied if o != t),
        lambda t: sum(h2h_maps[t][o][0] - h2h_maps[t][o][1] for o in tied if o != t),
        lambda t: sum(h2h_rounds[t][o][0] - h2h_rounds[t][o][1] for o in tied if o != t),
        lambda t: stats[t]['map_w'] - stats[t]['map_l'],
        lambda t: stats[t]['rnd_w'] - stats[t]['rnd_l'],
    ]
    for key_fn in criteria:
        res, split = _split_and_resolve(tied, key_fn, stats, h2h, h2h_maps, h2h_rounds)
        if split:
            return res
    return random.sample(tied, len(tied))


def compute_standings(stats, h2h, h2h_maps, h2h_rounds) -> list:
    sorted_by_wins = sorted(TEAMS, key=lambda t: stats[t]['wins'], reverse=True)
    result = []
    i = 0
    while i < len(sorted_by_wins):
        j = i + 1
        while j < len(sorted_by_wins) and \
              stats[sorted_by_wins[j]]['wins'] == stats[sorted_by_wins[i]]['wins']:
            j += 1
        tied = sorted_by_wins[i:j]
        result.extend(
            _resolve_group(tied, stats, h2h, h2h_maps, h2h_rounds)
            if len(tied) > 1 else tied
        )
        i = j
    return result


def run_simulation(match_results: dict, n_sims: int = 100_000) -> dict:
    n = len(TEAMS)
    rank_counts = {t: [0] * n for t in TEAMS}

    for _ in range(n_sims):
        stats      = blank_stats()
        h2h        = blank_h2h()
        h2h_maps   = blank_h2h_maps()
        h2h_rounds = blank_h2h_rounds()

        for m in SCHEDULE:
            mid = m['id']
            t1, t2 = m['team1'], m['team2']

            if mid in match_results:
                res    = match_results[mid]
                winner = res['winner']
                loser  = t2 if winner == t1 else t1
                mw, ml, rw, rl = res['map_w'], res['map_l'], res['rnd_w'], res['rnd_l']
            else:
                sim    = sim_match()
                winner, loser = (t1, t2) if random.random() < 0.5 else (t2, t1)
                mw, ml, rw, rl = sim['map_w'], sim['map_l'], sim['rnd_w'], sim['rnd_l']

            apply_result(stats, h2h, h2h_maps, h2h_rounds,
                         winner, loser, mw, ml, rw, rl)

        ordered = compute_standings(stats, h2h, h2h_maps, h2h_rounds)
        for rank, team in enumerate(ordered):
            rank_counts[team][rank] += 1

    return {
        t: {r + 1: rank_counts[t][r] / n_sims * 100 for r in range(n)}
        for t in TEAMS
    }


# ============================================================
# 現在の順位計算（入力済み試合のみ）
# ============================================================

def current_standings(match_results: dict):
    stats      = blank_stats()
    h2h        = blank_h2h()
    h2h_maps   = blank_h2h_maps()
    h2h_rounds = blank_h2h_rounds()

    for m in SCHEDULE:
        if m['id'] not in match_results:
            continue
        res    = match_results[m['id']]
        winner = res['winner']
        loser  = m['team2'] if winner == m['team1'] else m['team1']
        apply_result(stats, h2h, h2h_maps, h2h_rounds, winner, loser,
                     res['map_w'], res['map_l'], res['rnd_w'], res['rnd_l'])

    ordered = sorted(
        TEAMS,
        key=lambda t: (
            stats[t]['wins'],
            stats[t]['map_w'] - stats[t]['map_l'],
            stats[t]['rnd_w'] - stats[t]['rnd_l'],
        ),
        reverse=True,
    )
    return ordered, stats


# ============================================================
# ヒートマップ描画
# ============================================================

def draw_heatmap(pcts: dict, n_sims: int) -> plt.Figure:
    n_ranks = len(TEAMS)

    teams_sorted = sorted(
        TEAMS,
        key=lambda t: sum(r * pcts[t].get(r, 0) / 100 for r in range(1, n_ranks + 1))
    )

    data = [[pcts[t].get(r, 0) for r in range(1, n_ranks + 1)]
            for t in teams_sorted]
    df = pd.DataFrame(data,
                      index=teams_sorted,
                      columns=[f"#{r}" for r in range(1, n_ranks + 1)])

    fig, ax = plt.subplots(figsize=(13, 10))
    sns.heatmap(df, annot=True, fmt=".1f", cmap="YlGnBu",
                ax=ax, cbar_kws={'label': 'Percentage (%)'},
                linewidths=0.5, square=True,
                annot_kws={'size': 13})

    # 直通ライン（2位と3位の間）
    ax.axvline(x=N_DIRECT, color='gold', linewidth=2.5, linestyle='--')
    # プレーオフライン（6位と7位の間）
    ax.axvline(x=N_PLAYOFF, color='crimson', linewidth=2.5, linestyle='--')

    ax.text(N_DIRECT / 2, -0.5, '直通',
            color='goldenrod', ha='center', fontsize=11, fontweight='bold',
            transform=ax.get_xaxis_transform())
    ax.text(N_DIRECT + (N_PLAYOFF - N_DIRECT) / 2, -0.5, 'プレーオフ',
            color='steelblue', ha='center', fontsize=11, fontweight='bold',
            transform=ax.get_xaxis_transform())
    ax.text(N_PLAYOFF + (n_ranks - N_PLAYOFF) / 2, -0.5, '敗退',
            color='gray', ha='center', fontsize=11,
            transform=ax.get_xaxis_transform())

    ax.set_title(f"VCJ 2026 Split2 Main Stage - Final Standings % (n={n_sims:,})",
                 fontsize=14, pad=16)
    ax.set_xlabel("Final Rank", fontsize=12, labelpad=8)
    ax.set_ylabel("")
    ax.tick_params(axis='y', rotation=0)

    plt.tight_layout(pad=4)
    return fig


# ============================================================
# Streamlit アプリ本体
# ============================================================

def main():
    st.set_page_config(
        page_title="VCJ 2026 Split2 Main Stage Sim",
        layout="wide",
        page_icon="🎮",
    )

    st.title("🎮 VCJ 2026 Split2 Main Stage シミュレーション")
    st.caption(
        "上位2チームがオフライン大会へ直接進出 | "
        "3〜6位がSeason Finalsプレーオフへ進出 | "
        "タイブレーク: 公式 11.7 準拠"
    )

    with st.sidebar:
        st.header("⚙️ 設定")
        n_sims = st.selectbox(
            "シミュレーション回数",
            [10_000, 50_000, 100_000],
            index=2,
            format_func=lambda x: f"{x:,} 回",
        )

        st.divider()
        st.header("📂 データ管理")

        results = load_results()

        if st.button("🔄 全結果をリセット", use_container_width=True):
            save_results({})
            st.session_state.pop('sim_results', None)
            st.rerun()

        st.download_button(
            "💾 結果データをダウンロード (.json)",
            data=json.dumps(results, ensure_ascii=False, indent=2),
            file_name="vcj2026_main_results.json",
            mime="application/json",
            use_container_width=True,
        )

        uploaded = st.file_uploader("📤 結果データを読み込む (.json)", type=['json'])
        if uploaded:
            new_res = json.load(uploaded)
            save_results(new_res)
            st.session_state.pop('sim_results', None)
            st.rerun()

        st.divider()
        st.markdown("""
**Colab での起動方法:**
```python
!pip install streamlit pyngrok japanize-matplotlib
import subprocess, threading
def _run():
    subprocess.run(['streamlit','run','app.py',
                    '--server.port','8501','--server.headless','true'])
threading.Thread(target=_run, daemon=True).start()

from pyngrok import ngrok
url = ngrok.connect(8501)
print(url)
```
        """)

    tab_input, tab_sim = st.tabs(["📝 試合結果入力", "📊 シミュレーション結果"])

    # ======================================================
    # TAB 1 : 試合結果入力
    # ======================================================
    with tab_input:
        results = load_results()

        with st.form("results_form", border=True):
            new_inputs: dict = {}

            for week in [1, 2, 3, 4]:
                week_matches = [m for m in SCHEDULE if m['week'] == week]
                done_count = sum(1 for m in week_matches if m['id'] in results)

                with st.expander(
                    f"Week {week}  （{done_count}/{len(week_matches)} 試合入力済み）",
                    expanded=(done_count < len(week_matches))
                ):
                    hc = st.columns([3, 2, 1.5, 1.2, 1.2])
                    hc[0].markdown("**試合**")
                    hc[1].markdown("**勝者**")
                    hc[2].markdown("**MAPスコア**")
                    hc[3].markdown("**勝側RND**")
                    hc[4].markdown("**敗側RND**")

                    for m in week_matches:
                        mid = m['id']
                        t1, t2 = m['team1'], m['team2']
                        existing = results.get(mid, {})
                        done = mid in results

                        cols = st.columns([3, 2, 1.5, 1.2, 1.2])

                        status_icon = "✅" if done else "⏳"
                        cols[0].markdown(f"{status_icon} **{t1}**  vs  **{t2}**")

                        winner_opts = ['---', t1, t2]
                        curr_w      = existing.get('winner', '---')
                        curr_w_idx  = winner_opts.index(curr_w) if curr_w in winner_opts else 0
                        winner = cols[1].selectbox(
                            "勝者", winner_opts, index=curr_w_idx,
                            key=f"w_{mid}",
                            label_visibility='collapsed'
                        )

                        score_opts = ['2-0', '2-1']
                        curr_score = f"{existing.get('map_w', 2)}-{existing.get('map_l', 0)}"
                        curr_s_idx = score_opts.index(curr_score) if curr_score in score_opts else 0
                        score = cols[2].selectbox(
                            "スコア", score_opts, index=curr_s_idx,
                            key=f"s_{mid}",
                            label_visibility='collapsed'
                        )

                        rw = cols[3].number_input(
                            "勝RND", min_value=0, max_value=300,
                            value=int(existing.get('rnd_w', 0)),
                            key=f"rw_{mid}",
                            label_visibility='collapsed'
                        )
                        rl = cols[4].number_input(
                            "敗RND", min_value=0, max_value=300,
                            value=int(existing.get('rnd_l', 0)),
                            key=f"rl_{mid}",
                            label_visibility='collapsed'
                        )

                        new_inputs[mid] = {
                            'winner': winner, 'score': score,
                            'rnd_w': rw, 'rnd_l': rl,
                        }

            st.divider()
            submitted = st.form_submit_button(
                "💾  結果を保存する", type="primary", use_container_width=True
            )

        if submitted:
            for mid, inp in new_inputs.items():
                if inp['winner'] == '---':
                    results.pop(mid, None)
                else:
                    mw, ml = (2, 0) if inp['score'] == '2-0' else (2, 1)
                    results[mid] = {
                        'winner': inp['winner'],
                        'map_w': mw, 'map_l': ml,
                        'rnd_w': int(inp['rnd_w']),
                        'rnd_l': int(inp['rnd_l']),
                    }
            save_results(results)
            st.session_state.pop('sim_results', None)
            st.success("✅ 保存しました！シミュレーションタブで再実行してください。")
            st.rerun()

        st.subheader("📋 現在の順位表（入力済み試合のみ）")
        results = load_results()
        played_total = sum(1 for m in SCHEDULE if m['id'] in results)
        st.caption(f"試合済み: {played_total} / {len(SCHEDULE)}")

        ordered, stats = current_standings(results)
        rows = []
        for rank, t in enumerate(ordered, 1):
            s = stats[t]
            if rank <= N_DIRECT:
                status = "🥇 オフライン直通"
            elif rank <= N_PLAYOFF:
                status = "🎯 プレーオフ進出"
            else:
                status = "❌ 敗退"
            rows.append({
                '順位': rank, 'チーム': t,
                'W': s['wins'], 'L': s['losses'],
                'MAP': f"{s['map_w']}/{s['map_l']}",
                'RND差': s['rnd_w'] - s['rnd_l'],
                '状況': status,
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    # ======================================================
    # TAB 2 : シミュレーション結果
    # ======================================================
    with tab_sim:
        results   = load_results()
        played    = sum(1 for m in SCHEDULE if m['id'] in results)
        remaining = len(SCHEDULE) - played

        mc1, mc2, mc3 = st.columns(3)
        mc1.metric("試合済み", f"{played} / {len(SCHEDULE)}")
        mc2.metric("残り試合数（シミュ対象）", remaining)
        mc3.metric("シミュレーション回数", f"{n_sims:,}")

        run_btn = st.button(
            "🚀  シミュレーション実行",
            type="primary",
            use_container_width=True,
        )

        if run_btn:
            with st.spinner(f"シミュレーション中… {n_sims:,}回　しばらくお待ちください"):
                pcts = run_simulation(results, n_sims=n_sims)
            st.session_state['sim_results'] = pcts
            st.session_state['sim_n_sims']  = n_sims
            st.success("✅ 完了！")

        if 'sim_results' not in st.session_state:
            st.info("「シミュレーション実行」ボタンを押してください。")
            return

        pcts  = st.session_state['sim_results']
        sim_n = st.session_state.get('sim_n_sims', n_sims)

        st.subheader("📊 最終順位パーセンテージ（ヒートマップ）")
        fig = draw_heatmap(pcts, sim_n)
        st.pyplot(fig)

        buf = io.BytesIO()
        fig.savefig(buf, format='png', dpi=200, bbox_inches='tight')
        buf.seek(0)
        st.download_button(
            "📥 ヒートマップ画像をダウンロード (PNG)",
            data=buf,
            file_name="vcj2026_main_sim_heatmap.png",
            mime="image/png",
            use_container_width=True,
        )
        plt.close(fig)

        st.subheader("🏆 進出確率サマリー")
        n_ranks = len(TEAMS)
        sorted_teams = sorted(
            TEAMS,
            key=lambda t: sum(r * pcts[t].get(r, 0) / 100 for r in range(1, n_ranks + 1))
        )
        rows = []
        for t in sorted_teams:
            direct_pct  = sum(pcts[t].get(r, 0) for r in range(1, N_DIRECT + 1))
            playoff_pct = sum(pcts[t].get(r, 0) for r in range(N_DIRECT + 1, N_PLAYOFF + 1))
            adv_pct     = direct_pct + playoff_pct
            breakdown = "  /  ".join(
                f"{r}位: {pcts[t].get(r, 0):.1f}%"
                for r in range(1, n_ranks + 1)
                if pcts[t].get(r, 0) > 0
            )
            rows.append({
                'チーム': t,
                'オフライン直通': f"{direct_pct:.1f}%",
                'プレーオフ進出': f"{playoff_pct:.1f}%",
                '進出合計': f"{adv_pct:.1f}%",
                '順位内訳': breakdown,
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        st.subheader("📈 詳細順位表")
        detail_rows = []
        for t in sorted_teams:
            direct  = sum(pcts[t].get(r, 0) for r in range(1, N_DIRECT + 1))
            playoff = sum(pcts[t].get(r, 0) for r in range(N_DIRECT + 1, N_PLAYOFF + 1))
            row = {
                'チーム': t,
                '直通': f"{direct:.1f}%",
                'プレーオフ': f"{playoff:.1f}%",
            }
            for r in range(1, n_ranks + 1):
                row[f"{r}位"] = f"{pcts[t].get(r, 0):.1f}%"
            detail_rows.append(row)
        st.dataframe(pd.DataFrame(detail_rows), use_container_width=True, hide_index=True)


if __name__ == '__main__':
    main()
