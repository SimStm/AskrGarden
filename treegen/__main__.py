import sys

from .frames import FLAG, worker

if sys.argv[1:2] == [FLAG]:  # a helper process of the impostor bake: it needs nothing else of the program
    sys.exit(worker(sys.argv[2:]))

from .cli import main  # noqa: E402

sys.exit(main())
