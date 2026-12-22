from evaluation.run import same_rows


def test_order_extra_columns_and_rounding_are_forgiven():
    expected = [("Books", 10.004), ("Home", 20)]
    actual = [[20.0, 4, "Home"], [10.0, 1, "Books"]]
    assert same_rows(expected, actual)


def test_wrong_answers_are_caught():
    assert not same_rows([("Books", 10)], [["Books", 11]])
    assert not same_rows([("Books",)], [["Books"], ["Home"]])
    assert not same_rows([("a", 1), ("b", 2)], [["a", 2], ["b", 1]])
