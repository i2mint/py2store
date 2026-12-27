"""
Utils to load stores from store specifications.
Includes the logic to allow configurations (and defaults) to be parametrized by external environmental
variables and files.

Every data-sourced problem has it's problem-relevant stores. Once you get your stores right, along with the
right access credentials, indexing, serialization, caching, filtering etc. you'd like to be able to name, save
and/or share this specification, and easily get access to it later on.

Here are tools to help you out.

There are two main key-value stores: One for configurations the user wants to reuse, and the other for the user's
desired defaults. Both have the same structure:

    * first level key: Name of the resource (should be a valid python variable name)
    * The reminder is more or less free form (until the day we lay out some schemas for this)

The system will look for the specification of user_configs and user_defaults in a json file.
The filepath to this json file can specified in environment variables
    PY2STORE_CONFIGS_JSON_FILEPATH and PY2STORE_DEFAULTS_JSON_FILEPATH

respectively.
By default, they are::

    ~/.py2store_configs.json and ~/.py2store_defaults.json

respectively.

The other files (the ``*.json`` configs, the ``my`` folder behind ``myconfigs`` and the
``stores`` folder behind ``mystores``) are in one folder: the one ``PY2STORE_CONFIGS_DIR``
names, else ``~/.py2store_configs`` if it holds anything (with a warning that names the new
place), else ``py2store`` in the app data folder (``~/.local/share/py2store``;
``%LOCALAPPDATA%\\py2store`` on Windows). Nothing is copied or moved from one to the other.
"""

import os
import importlib
from warnings import warn
from functools import reduce
from operator import getitem
from config2py import get_app_folder
from py2store.util import str_to_var_str
from py2store.sources import AttrDict

FAK = "$fak"


# TODO: Make a config_utils.py module to centralize config tools (configs for access is just one -- serializers another)
# TODO: Integrate (external because not standard lib) other safer tools for secrets, such as:
#  https://github.com/SimpleLegal/pocket_protector


def getenv(name, default=None):
    """Like os.getenv, but removes a suffix \\r character if present (problem with some env var systems)"""
    v = os.getenv(name, default)
    if v.endswith("\r"):
        return v[:-1]
    else:
        return v


def assert_callable(f: callable) -> callable:
    """Return ``f`` unchanged if it is callable, else raise ``AssertionError``."""
    assert callable(f), f"Is not callable: {f}"
    return f


def dotpath_to_obj(dotpath):
    """Loads and returns the object referenced by the string DOTPATH_TO_MODULE.OBJ_NAME"""
    *module_path, obj_name = dotpath.split(".")
    if len(module_path) > 0:
        return getattr(importlib.import_module(".".join(module_path)), obj_name)
    else:
        return importlib.import_module(obj_name)


def dotpath_to_func(f: (str, callable)) -> callable:
    """Loads and returns the function referenced by f,
    which could be a callable or a DOTPATH_TO_MODULE.FUNC_NAME dotpath string to one.
    """

    if isinstance(f, str):
        if "." in f:
            *module_path, func_name = f.split(".")
            f = getattr(importlib.import_module(".".join(module_path)), func_name)
        else:
            f = getattr(importlib.import_module("py2store"), f)

    return assert_callable(f)


def compose(*functions):
    """Make a function that is the composition of the input functions"""
    return reduce(lambda f, g: lambda x: f(g(x)), functions, lambda x: x)


def dflt_func_loader(f) -> callable:
    """Loads and returns the function referenced by f,
    which could be a callable or a DOTPATH_TO_MODULE.FUNC_NAME dotpath string to one, or a pipeline of these
    """
    if isinstance(f, str) or callable(f):
        return dotpath_to_func(f)
    else:
        return compose(*map(dflt_func_loader, f))


def _fakit(f: callable, a: (tuple, list), k: dict):
    return f(*(a or ()), **(k or {}))


def fakit_from_dict(d, func_loader=assert_callable):
    """Call the function in ``d['f']`` (through ``func_loader``) with the args ``d['a']`` and kwargs ``d['k']``, both optional."""
    return _fakit(func_loader(d["f"]), a=d.get("a", ()), k=d.get("k", {}))


def fakit_from_tuple(t: (tuple, list), func_loader: callable = dflt_func_loader):
    """Call the function in ``t[0]`` (through ``func_loader``) with the args and kwargs in the rest of ``t``.

    ``t`` has 1 to 3 elements: ``(f,)``, ``(f, args)``, ``(f, kwargs)`` or ``(f, args, kwargs)``,
    where ``args`` is a tuple or list and ``kwargs`` a dict.

    >>> fakit_from_tuple((len, ['abc']))
    3
    >>> fakit_from_tuple(('builtins.len', ['ab']))
    2
    >>> fakit_from_tuple((dict, (), {'x': 1}))
    {'x': 1}
    """
    f = func_loader(t[0])
    a = ()
    k = {}
    assert len(t) in {
        1,
        2,
        3,
    }, "A tuple fak must be of length 1, 2, or 3. No more, no less."
    if len(t) > 1:
        if isinstance(t[1], dict):
            k = t[1]
        else:
            assert isinstance(t[1], (tuple, list)), (
                "argument specs should be dict, tuple, or list"
            )
            a = t[1]
        if len(t) > 2:
            if isinstance(t[2], dict):
                assert not k, "can only have one kwargs"
                k = t[2]
            else:
                assert isinstance(t[2], (tuple, list)), (
                    "argument specs should be dict, tuple, or list"
                )
                assert not a, "can only have one args"
                a = t[2]
    return _fakit(f, a, k)


def fakit(fak, func_loader=dflt_func_loader):
    """Execute a fak with given f, a, k and function loader.

    Essentially returns ``func_loader(f)(*a, **k)``

    Args:
        fak: A (f, a, k) specification. Could be a tuple or a dict (with 'f', 'a', 'k' keys). All but f are optional.
        func_loader: A function returning a function. This is where you specify any validation of func specification f,
            and/or how to get a callable from it.

    Returns:
        A python object.
    """

    if isinstance(fak, dict):
        return fakit_from_dict(fak, func_loader=func_loader)
    else:
        assert isinstance(fak, (tuple, list)), "fak should be dict, tuple, or list"
        return fakit_from_tuple(fak, func_loader=func_loader)


fakit.from_dict = fakit_from_dict
fakit.from_tuple = fakit_from_tuple

user_configs_dict = {}
user_defaults_dict = {}
user_configs = None
user_defaults = None
mystores = None


def mkdir_if_needed(dirpath, name=None, verbose=True):
    """Create ``dirpath`` if it does not exist, printing a note that calls it ``name`` (``verbose`` is accepted but not used)."""
    if not os.path.isdir(dirpath):
        name = name or "directory"
        print(f"The {name} doesn't exist. Making it: {dirpath}")
        os.mkdir(dirpath)


LEGACY_PY2STORE_CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".py2store_configs")
APP_DATA_PY2STORE_CONFIG_DIR = get_app_folder("py2store", folder_kind="data")


#: Files the file managers of macOS and Windows leave in the folders they show.
_FILE_MANAGER_LITTER = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})


def _holds_something(dirpath):
    """Whether there is anything in ``dirpath`` but (nested) empty folders and the files
    that file managers leave.

    A link inside counts as something, and so does what cannot be read.

    >>> from tempfile import TemporaryDirectory
    >>> with TemporaryDirectory() as d:
    ...     os.makedirs(os.path.join(d, "my"))
    ...     before = _holds_something(d)
    ...     open(os.path.join(d, "my", "a.json"), "w").close()
    ...     before, _holds_something(d)
    (False, True)
    """
    try:
        with os.scandir(dirpath) as entries:
            return any(
                _holds_something(entry.path)
                if entry.is_dir(follow_symlinks=False)
                else entry.name not in _FILE_MANAGER_LITTER
                for entry in entries
            )
    except OSError:
        return True


def _dflt_config_dir():
    """The old folder as long as it holds something, else the one in the app data folder.

    The old one comes first even if both hold files: it is the one that was read so far.
    Empty folders do not count, because importing py2store used to make them.
    """
    old = LEGACY_PY2STORE_CONFIG_DIR
    if os.path.realpath(old) == os.path.realpath(APP_DATA_PY2STORE_CONFIG_DIR):
        return APP_DATA_PY2STORE_CONFIG_DIR  # the old name is a link to the new folder
    if os.path.lexists(old) and _holds_something(old):
        return old
    return APP_DATA_PY2STORE_CONFIG_DIR


DFLT_PY2STORE_CONFIG_DIR = _dflt_config_dir()
DFLT_MY_CONFIGS_DIRNAME = "my"

try:
    import json

    user_configs_dirpath = os.path.expanduser(
        getenv("PY2STORE_CONFIGS_DIR", DFLT_PY2STORE_CONFIG_DIR)
    )
    # Without a known home, "~" stays as it is: no folder of that name is to be made.
    home_is_known = os.path.isabs(os.path.expanduser("~"))
    if home_is_known and user_configs_dirpath == APP_DATA_PY2STORE_CONFIG_DIR:
        os.makedirs(os.path.dirname(user_configs_dirpath), exist_ok=True)
    mkdir_if_needed(user_configs_dirpath, "user_configs_dirpath", verbose=True)
    my_configs_dirname = os.path.expanduser(
        getenv("MY_PY2STORE_DIR_NAME", DFLT_MY_CONFIGS_DIRNAME)
    )
    myconfigs_dirpath = os.path.join(user_configs_dirpath, my_configs_dirname)
    mkdir_if_needed(myconfigs_dirpath, "myconfigs_dirpath", verbose=True)

    if os.path.isdir(user_configs_dirpath):

        def directory_json_items():
            """Yield ``(name, contents)`` for every ``.json`` file in the user configs directory, warning about files that fail to decode."""
            for f in filter(
                lambda x: x.endswith(".json"), os.listdir(user_configs_dirpath)
            ):
                filepath = os.path.join(user_configs_dirpath, f)
                name, _ = os.path.splitext(f)
                try:
                    d = json.load(open(filepath))
                    yield str_to_var_str(name), d
                except json.JSONDecodeError:
                    warn(f"This json file couldn't be json-decoded: {filepath}")
                except Exception:
                    warn(
                        f"Unknown error when trying to json.load this file: {filepath}"
                    )

        user_configs = AttrDict(**{k: v for k, v in directory_json_items()})

        from py2store.base import KvStore
        from py2store.stores.local_store import (
            LocalJsonStore,
            LocalBinaryStore,
        )
        from py2store.trans import wrap_kvs
        from py2store.misc import MiscStoreMixin
        from functools import wraps

        if os.path.isdir(myconfigs_dirpath):
            from py2store.mixins import OverWritesNotAllowedMixin

            @OverWritesNotAllowedMixin.wrap
            class MyConfigs(MiscStoreMixin, LocalBinaryStore):
                """The user's config files under the ``my`` configs directory, as a store.

                A ``'name:key:subkey'`` key drills into the nested values of the ``name`` config.
                Overwriting and deleting entries are disabled, to keep the configs safe.
                """

                key_sep = ":"

                @wraps(LocalBinaryStore)
                def __init__(self, *args, **kwargs):
                    LocalBinaryStore.__init__(self, *args, **kwargs)
                    self._init_args_kwargs = (args, kwargs)
                    if len(args) > 0:
                        self.dirpath = args[0]
                    elif len(kwargs) > 0:
                        self.dirpath = kwargs[next(iter(kwargs))]

                def refresh(self):
                    """Sometimes you add a file, and you want to make sure your myconfigs sees it.
                    refresh() does that for you. It reinitializes the reader."""
                    args, kwargs = self._init_args_kwargs
                    self.__init__(*args, **kwargs)

                def get(self, k, default=None):
                    """``self[k]``, or ``default`` if the key is missing."""
                    try:
                        return self[k]
                    except KeyError:
                        return default

                def __getitem__(self, k):
                    try:
                        if self.key_sep not in k:
                            return super().__getitem__(k)
                        else:
                            return reduce(getitem, k.split(self.key_sep), self)
                    except KeyError:
                        raise KeyError(
                            f"The '{k}' key wasn't found. "
                            f"What this probably is, is that you need "
                            f"a file named '{k}' in your {self.dirpath} folder. Do that and try again."
                        )

                def get_config_value(self, k, path=None):
                    """The config named ``k``, or its ``path`` entry when ``path`` is given (``KeyError`` if ``path`` is not in it)."""
                    v = self.get(k)
                    if path is None:
                        return v
                    else:
                        if path in v:
                            return v[path]
                        else:
                            raise KeyError(f"I don't see any {path} in {k}")

                @property
                def rootdir(self):
                    """The directory the configs are read from."""
                    return self._prefix

                def __delitem__(self, k):
                    raise NotImplementedError(
                        "Deletion was disabled. "
                        "MyConfigs wants to keep your configs safe, so if you want to delete this config, "
                        "do it another way (like manually)."
                    )

            myconfigs = MyConfigs(myconfigs_dirpath)
            myconfigs.dirpath = myconfigs_dirpath
        else:
            warn(
                f"""The py2store-myconfigs directory wasn't found: {myconfigs_dirpath}
            If you want to have all the cool functionality of `myconfigs`, you should make this directory, 
            and put stuff in it. Here's to make it easy for you to do it. Go to a terminal and run this:
                mkdir {myconfigs_dirpath}
            """
            )

        class MyStores(KvStore):
            """Store specifications (json files under the user configs directory) that instantiate the store on read.

            A specification is a dict with a ``'$fak'`` entry holding an ``(f, a, k)`` specification, run through ``fakit``.
            """

            func_loader = staticmethod(dflt_func_loader)

            def _obj_of_data(self, data):
                if FAK in data:
                    return fakit(data[FAK], self.func_loader)
                else:
                    msg = "Case not handled by MyStores"
                    if isinstance(data, dict):
                        raise ValueError(f"{msg}: keys: {list(data.keys())}")
                    else:
                        raise ValueError(f"{msg}: type: {type(data)}")

            @property
            def configs(self):
                """The underlying store of raw specifications."""
                return self.store

        def without_json_ext(_id):
            """Strip the ``.json`` extension from ``_id``."""
            assert _id.endswith(".json"), "Should end with .json"
            return _id[: -len(".json")]

        def add_json_ext(k):
            """Append ``.json`` to ``k``."""
            return k + ".json"

        ExtLessJsonStore = wrap_kvs(
            LocalJsonStore,
            name="ExtLessJsonStore",
            key_decoder=without_json_ext,
            key_encoder=add_json_ext,
        )

        stores_json_path_format = os.path.join(
            user_configs_dirpath, "stores", "json", "{}.json"
        )
        mystores = MyStores(ExtLessJsonStore(stores_json_path_format))
        from py2store.trans import add_ipython_key_completions

        mystores = add_ipython_key_completions(mystores)
        mystores.dirpath = user_configs_dirpath

    else:
        warn(
            f"The configs directory wasn't found (please make it): {user_configs_dirpath}"
        )
        user_configs_filepath = os.path.expanduser(
            getenv("PY2STORE_CONFIGS_JSON_FILEPATH", "~/.py2store_configs.json")
        )
        if os.path.isfile(user_configs_filepath):
            user_configs_dict = json.load(open(user_configs_filepath))
            user_configs = AttrDict(
                **{str_to_var_str(k): v for k, v in user_configs_dict.items()}
            )

    user_defaults_filepath = os.path.expanduser(
        getenv("PY2STORE_DEFAULTS_JSON_FILEPATH", "~/.py2store_defaults.json")
    )
    if os.path.isfile(user_defaults_filepath):
        user_defaults_dict = json.load(open(user_defaults_filepath))
        user_defaults = AttrDict(
            **{str_to_var_str(k): v for k, v in user_defaults_dict.items()}
        )

except Exception as e:
    warn(f"There was an exception when trying to get configs and defaults: {e}")

# Outside of the ``try``: a filter that makes this warning an error raises it as it is
if (
    "PY2STORE_CONFIGS_DIR" not in os.environ
    and DFLT_PY2STORE_CONFIG_DIR == LEGACY_PY2STORE_CONFIG_DIR
):
    warn(
        f"py2store reads its configs from {LEGACY_PY2STORE_CONFIG_DIR}, but their place is "
        f"now {APP_DATA_PY2STORE_CONFIG_DIR}. To stop this warning, move everything that is "
        "in the old folder (hidden files too) into the new one and delete the old one; "
        "py2store does not do it for you. Check first that nothing else reads the old "
        "folder. To stay with the old folder, set the environment variable "
        "PY2STORE_CONFIGS_DIR to it.",
        FutureWarning,
        stacklevel=2,
    )
