"""Run the installed Sherlock CLI with GUI-oriented query settings."""
from sherlock_project import sherlock

# The GUI already checks for updates, so the CLI need not make a second request.
_original_get = sherlock.requests.get
def gui_get(url, *args, **kwargs):
    if url == sherlock.forge_api_latest_release:
        class LocalRelease:
            text = '{"tag_name":"v' + sherlock.__version__ + '"}'
        return LocalRelease()
    return _original_get(url, *args, **kwargs)
sherlock.requests.get = gui_get

# Increase only the site-query pool; the upstream source remains untouched.
_original_init = sherlock.SherlockFuturesSession.__init__
def gui_init(self, *args, **kwargs):
    if kwargs.get('max_workers', 0) >= 20:
        kwargs['max_workers'] = 50
    _original_init(self, *args, **kwargs)
sherlock.SherlockFuturesSession.__init__ = gui_init
sherlock.main()

