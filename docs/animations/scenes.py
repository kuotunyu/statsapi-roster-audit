"""Explainer animations for statsapi-roster-audit, rendered with Manim Community.

All players and teams are invented. Render, for example:
    manim -qm --format=gif docs/animations/scenes.py ExactCapHidesErrors
"""
from manim import (BLUE_C, DOWN, GREEN_C, GREY_B, GREY_D, LEFT, ORIGIN, RED_C, RIGHT, UP,
                   WHITE, YELLOW_C, Arrow, Circle, Create, DashedLine, Dot, FadeIn, FadeOut,
                   GrowArrow, Indicate, Line, RoundedRectangle, Scene, SurroundingRectangle,
                   Text, Transform, VGroup, Write, config)

config.background_color = "#0f1117"
FONT = "Consolas"


def label(s, size=26, color=WHITE):
    return Text(s, font=FONT, font_size=size, color=color)


def roster_grid(n, cols=9, color=BLUE_C):
    dots = VGroup(*[Dot(radius=0.13, color=color) for _ in range(n)])
    dots.arrange_in_grid(cols=cols, buff=0.28)
    return dots


class ExactCapHidesErrors(Scene):
    """A full roster is not a pass: one stale player and one missing player cancel out."""

    def construct(self):
        title = label("Is a full roster a correct roster?", 34).to_edge(UP)
        self.play(Write(title))

        grid = roster_grid(26).shift(LEFT * 2.2 + DOWN * 0.2)
        box = RoundedRectangle(corner_radius=0.2, width=grid.width + 0.7, height=grid.height + 0.9,
                               color=GREY_B).move_to(grid).shift(UP * 0.15)
        head = label("date= roster", 22, GREY_B).next_to(box, UP, buff=0.1)
        count = label("26 / 26", 40, GREEN_C).next_to(box, RIGHT, buff=1.4).shift(UP * 0.8)
        verdict = label("headcount OK", 24, GREEN_C).next_to(count, DOWN)
        self.play(FadeIn(box), FadeIn(head), Create(grid, lag_ratio=0.05), run_time=2)
        self.play(FadeIn(count), FadeIn(verdict))
        self.wait(0.5)

        stale = grid[25]
        self.play(stale.animate.set_color(RED_C).scale(1.4))
        self.play(Indicate(stale, color=RED_C, scale_factor=1.6))
        t1 = label("optioned 3 days ago,\nstill listed", 20, RED_C).next_to(box, DOWN, buff=0.25).align_to(box, LEFT)
        self.play(FadeIn(t1))

        missing = Dot(radius=0.13, color=YELLOW_C).next_to(box, RIGHT, buff=0.8).shift(DOWN * 1.3)
        t2 = label("started today,\nnot listed", 20, YELLOW_C).next_to(missing, RIGHT)
        self.play(FadeIn(missing, shift=LEFT * 0.5), FadeIn(t2))
        self.wait(0.6)

        cancel = label("+1 stale  -1 missing  = 26", 26, WHITE).to_edge(DOWN).shift(UP * 0.3)
        self.play(Write(cancel))
        self.play(Indicate(count, color=WHITE))
        self.wait(0.6)

        out = VGroup(
            label("roster_vs_appearances(...)", 22, GREY_B),
            label("missing  = [started_today]", 22, YELLOW_C),
            label("residual = [optioned_3_days_ago]", 22, RED_C),
        ).arrange(DOWN, aligned_edge=LEFT).move_to(cancel).shift(UP * 0.35)
        self.play(FadeOut(cancel), FadeOut(verdict))
        self.play(FadeIn(out, shift=UP * 0.2))
        bad = label("count never sees it", 24, RED_C).next_to(count, DOWN)
        self.play(FadeIn(bad))
        self.wait(2)


class SnapshotVsDateLookup(Scene):
    """A roster saved on the day versus the same day rebuilt later with date=."""

    def construct(self):
        title = label("Same day, two answers", 34).to_edge(UP)
        self.play(Write(title))

        axis = Line(LEFT * 6, RIGHT * 6, color=GREY_B).shift(DOWN * 0.3)
        self.play(Create(axis))
        ticks = [(-4.5, "Day X\n06:20 UTC"), (-1.5, "Day X\nfirst pitch"), (4.3, "months later")]
        marks = VGroup()
        for x, s in ticks:
            marks.add(Line(UP * 0.15, DOWN * 0.15, color=GREY_B).move_to(axis.point_from_proportion((x + 6) / 12)))
            marks.add(label(s, 18, GREY_B).next_to(marks[-1], DOWN))
        self.play(FadeIn(marks))

        def roster_card(x, listed, caption, color):
            g = roster_grid(26 if listed else 25, cols=7, color=color).scale(0.6)
            frame = RoundedRectangle(corner_radius=0.15, width=g.width + 0.4, height=g.height + 0.6,
                                     color=color).move_to(g).shift(UP * 0.1)
            cap = label(caption, 18, color).next_to(frame, UP, buff=0.08)
            grp = VGroup(frame, g, cap).move_to([x, 1.8, 0])
            return grp, g

        snap, sg = roster_card(-4.5, False, "archived snapshot\n(no date=)", BLUE_C)
        self.play(FadeIn(snap, shift=DOWN * 0.3))
        miss = label("player P: not listed", 20, BLUE_C).next_to(snap, DOWN, buff=0.15)
        self.play(FadeIn(miss))
        self.wait(0.4)

        look, lg = roster_card(4.3, True, "lookup with\ndate=Day X", YELLOW_C)
        self.play(FadeIn(look, shift=DOWN * 0.3))
        lg[-1].set_color(RED_C)
        hit = label("player P: listed", 20, YELLOW_C).next_to(look, DOWN, buff=0.15)
        self.play(FadeIn(hit), Indicate(lg[-1], color=RED_C, scale_factor=2))

        arrow = Arrow(look.get_left(), snap.get_right(), color=RED_C, buff=0.2)
        diff = label("mismatch", 24, RED_C).next_to(arrow, UP, buff=0.05)
        self.play(GrowArrow(arrow), FadeIn(diff))
        self.wait(0.6)

        note = VGroup(
            label("Different parameters, fetched at different times.", 22, GREY_B),
            label("It shows a mismatch, not that data was rewritten.", 22, WHITE),
            label("For backtests: save inputs on the day, log fetch times.", 22, GREEN_C),
        ).arrange(DOWN).to_edge(DOWN).shift(UP * 0.1)
        self.play(FadeOut(miss), FadeOut(hit), FadeIn(note[0]))
        self.play(FadeIn(note[1]))
        self.play(FadeIn(note[2]))
        self.wait(2)


class SameDayInOut(Scene):
    """Same filing date in and out; effectiveDate separates true pairs from false ones."""

    def construct(self):
        title = label("Activated and optioned on the same day", 32).to_edge(UP)
        self.play(Write(title))

        def tx_row(code, eff, color):
            r = RoundedRectangle(corner_radius=0.1, width=5.6, height=0.6, color=color)
            t = label(f"{code:<10} effective {eff}", 20, color).move_to(r)
            return VGroup(r, t)

        left_head = label("case A", 24, GREEN_C)
        a1 = tx_row("activated", "06-07", GREEN_C)
        a2 = tx_row("optioned", "06-07", GREEN_C)
        case_a = VGroup(left_head, a1, a2).arrange(DOWN, buff=0.2).shift(LEFT * 3.3 + UP * 0.9)
        right_head = label("case B", 24, GREY_B)
        b1 = tx_row("recalled", "06-08", GREY_B)
        b2 = tx_row("optioned", "06-07", GREY_B)
        case_b = VGroup(right_head, b1, b2).arrange(DOWN, buff=0.2).shift(RIGHT * 3.3 + UP * 0.9)
        filed = label("both filed on 06-07", 22, GREY_B).next_to(title, DOWN, buff=0.25)
        self.play(FadeIn(filed))
        self.play(FadeIn(case_a, shift=RIGHT * 0.3), FadeIn(case_b, shift=LEFT * 0.3))
        self.wait(0.5)

        ok = label("same_effective = True", 22, GREEN_C).next_to(case_a, DOWN, buff=0.3)
        no = label("same_effective = False\n(a common false positive)", 22, RED_C).next_to(case_b, DOWN, buff=0.3)
        self.play(FadeIn(ok), FadeIn(no))
        self.play(case_b.animate.set_opacity(0.35), no.animate.set_opacity(0.6))
        self.wait(0.4)

        days = VGroup(*[label(s, 20, GREY_B) for s in ("06-07", "+1", "+7", "+21")]).arrange(RIGHT, buff=1.0)
        days.to_edge(DOWN).shift(UP * 1.1 + LEFT * 3.3)
        dots = VGroup(*[Circle(radius=0.16, color=RED_C, fill_opacity=0.9).next_to(d, UP, buff=0.15)
                        for d in days[1:]])
        cap = label("example: still listed? red = yes, grey = no", 18, WHITE).next_to(days, DOWN, buff=0.2)
        self.play(FadeIn(days), FadeIn(cap))
        self.play(FadeIn(dots[0]), FadeIn(dots[1]))
        self.play(FadeIn(dots[2].set_color(GREY_D).set_fill(GREY_D)))

        stat = VGroup(
            label("our 2024-26 audit, +7 days:", 20, GREY_B),
            label("same-day pairs   22 / 172  (13%)", 22, RED_C),
            label("plain options     1 / 379", 22, GREEN_C),
            label("below our preset threshold:\na low-frequency pattern", 18, GREY_B),
        ).arrange(DOWN, aligned_edge=LEFT).to_edge(DOWN).shift(RIGHT * 3.2 + UP * 0.2)
        self.play(FadeIn(stat, shift=UP * 0.2), run_time=1.5)
        self.wait(2.5)
