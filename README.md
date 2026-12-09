# Art Matrix plugin sources

The working sources of my plugins for the [Pimoroni Art Matrix](https://shop.pimoroni.com/products/artmatrix),
one folder per plugin project, each with its own tools, simulator, captures and previews.

The public plugin repository, [vwillcox/artmatrix-my-plugins](https://github.com/vwillcox/artmatrix-my-plugins),
is built from these folders by `repo-tools/build_repo.py`: edit here, then rebuild it.

    python3 repo-tools/build_repo.py --dry-run   # check everything, write nothing
    python3 repo-tools/build_repo.py             # build into ~/Projects/artmatrix-my-plugins

Each project's `build/` output (the .mpy files the board runs) is not kept in git;
`tools/build.sh` in a project, or `build_repo.py --build`, makes it again.
