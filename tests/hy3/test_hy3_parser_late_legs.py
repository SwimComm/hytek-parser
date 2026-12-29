from hytek_parser import parse_hy3

A1 = "A107Results From MM to TM    Hy-Tek, Ltd    MM5 8.0Fd     02032025  9:00 AMExample Swimming        - For Office Use Only License78"
B1 = "B1WMTest Championships 2025                    EXAMPLE CENTER                               013120250201202501312025   0        87"
B2 = "B2                                                                                          010103Y1  7.00                      71"
C1 = "C1{code:<5}{name:<30}{short:<16}VATest Contact                  Test Contact                     0  0      03"
C2 = "C2                                                                                          VA          USA                     58"
C3 = "C3                                                                                                                              46"
F1 = "F1FOO  A   0FFG   200E  0109  0S 30.00  2   112.37Y  112.37Y   52.00    0.00   NN   4           NA                              29"
F2 = "F2F  111.06Y       0  2  6  4   4  0  111.00  111.16    0.00       111.06     0.00                    10272023                  46"


def _d1(i):
    return f"D1F{i:5d}Swimmer{i:<13}First{i:<15}" + " " * 40 + "10272010 13" + " " * 29 + "00"


def _f3(legs):
    body = "".join(f"F{mid:5d}SwimmF{leg}" for mid, leg in legs)
    return f"F3{body:<128}00"


def _lines():
    return [
        A1, B1, B2,
        C1.format(code="FOO", name="Foo Club", short="Foo"), C2, C3,
        _d1(101), _d1(102),
        F1, F2, _f3([(101, 1), (103, 2), (102, 3), (104, 4)]),
        C1.format(code="BAR", name="Bar Club", short="Bar"), C2, C3,
        _d1(103), _d1(104),
        "Z0",
    ]


def test_parse_hy3_fills_late_legs(tmp_path):
    path = tmp_path / "late.hy3"
    path.write_text("\n".join(_lines()) + "\n")
    file = parse_hy3(path)
    entry = next(iter(file.meet.events.values())).entries[0]
    assert [entry.swimmers[k].meet_id for k in (1, 2, 3, 4)] == [101, 103, 102, 104]
    assert [entry.round_swimmers["F"][k].meet_id for k in (1, 2, 3, 4)] == [101, 103, 102, 104]
    assert file.pending_relay_legs == []
