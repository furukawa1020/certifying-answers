"""Recompute the finite verification counts in Section 7.1."""
import check_interval
import check_min
import independent9
import sharp10
import test_opt


def run():
    if not __debug__:
        raise RuntimeError('Run without -O or PYTHONOPTIMIZE.')
    assert test_opt.main() == (19_890, 211_481, 186_148, 39_780)
    assert check_interval.test() == 7_198

    cases, extra = check_min.test()
    deep_cases, deep_extra = check_min.test(50, True)
    assert (cases + deep_cases, extra + deep_extra) == (105_889, 2_794)
    print('Theorem 6:', cases + deep_cases, 'pairs,', extra + deep_extra, 'needing more checks')

    counts = independent9.main()
    assert counts['theorem6'] == 52_158
    assert counts['theorem6_nonzero'] == 36_350
    assert [counts['extra_%d' % n] for n in range(4)] == [15_808, 26_968, 8_572, 810]

    tally = sharp10.enumerate_boxes()
    assert (tally['cases'], tally['subsets']) == (106_146, 5_834_706)
    print('Joint:', tally['cases'], 'cases,', tally['subsets'], 'subsets')
    for k in (1, 2, 3, 20, 108):
        for m in (1, 2, 3, 17):
            assert sharp10.construction(k, m) == (k + 1) * m
    print('Joint tight examples passed, including 63 versus 1 at k=20, m=3.')


if __name__ == '__main__':
    run()
