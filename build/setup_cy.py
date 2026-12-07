from setuptools import setup
from Cython.Build import cythonize
setup(ext_modules=cythonize(["beatinfo.py", "yt.py", "tags.py", "daw.py", "app.py"],
      compiler_directives={"language_level": 3, "binding": False, "emit_code_comments": False}, quiet=True))
