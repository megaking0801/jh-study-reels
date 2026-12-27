"""範例：用面積說明 (a+b)² 為什麼不等於 a²+b²（直式 1080×1920，30fps，無聲）。"""
from manim import *

config.pixel_width, config.pixel_height = 1080, 1920
config.frame_width, config.frame_height = 9, 16
config.frame_rate = 30
FONT = "Noto Sans TC"  # 沒裝這個字型時，系統會自動換成其他中文字型


class SquareArea(Scene):
    def construct(self):
        a, b = 3.2, 2.0

        def rect(w, h, color, x, y):
            return Rectangle(width=w, height=h, fill_color=color, fill_opacity=0.8,
                             stroke_color=WHITE).move_to([x, y, 0])

        title = Text("(a+b)² 不等於 a²+b²", font=FONT, font_size=60).to_edge(UP, buff=2)
        sq_a, sq_b = rect(a, a, BLUE, -b / 2, b / 2), rect(b, b, GREEN, a / 2, -a / 2)
        ab_1, ab_2 = rect(b, a, RED, a / 2, b / 2), rect(a, b, RED, -b / 2, -a / 2)
        tags = [MathTex(t, font_size=72).move_to(r) for t, r in
                [("a^2", sq_a), ("b^2", sq_b), ("ab", ab_1), ("ab", ab_2)]]
        rule = MathTex(r"(a+b)^2=a^2+", r"2ab", r"+b^2", font_size=80).shift(DOWN * 4.5)
        rule[1].set_color(YELLOW)

        self.play(Write(title))
        self.play(Create(sq_a), Create(sq_b), FadeIn(*tags[:2]))
        self.play(GrowFromCenter(ab_1), GrowFromCenter(ab_2), FadeIn(*tags[2:]))
        self.play(Write(rule))
        self.wait(1)
