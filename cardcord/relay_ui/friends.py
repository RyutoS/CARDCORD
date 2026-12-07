# CardCord — Created by Ryuto.
"""Friends via the rendered official client; no token or private endpoint."""
import hashlib
from pathlib import Path

HOME = '/channels/@me'
FRIEND_ROWS = '[class*="peopleListItem_"]'
MESSAGE_BUTTONS = ', '.join(
    f'[{attr}="{label}" i]'
    for attr in ('aria-label', 'title')
    for label in ('Message', 'Send Message', 'Mensagem', 'Enviar mensagem')
)


def read_script(name):
    source = Path(__file__).with_name(name).read_text(encoding='utf-8')
    # Keep the source credit on disk, but pass a bare function to Playwright.
    if source.startswith('// CardCord'):
        source = source.split('\n', 1)[1]
    return source.strip()


FRIEND_ROW_JS = read_script('friend_row.js')
ONLINE_TAB_JS = read_script('online_tab.js')
FRIEND_READ_JS = '() => {const rowInfo = '+FRIEND_ROW_JS+';const tabInfo = '+ONLINE_TAB_JS+';return ('+read_script('friends_list.js')+')();}'


def friend_key(row):
    return 'friend:' + hashlib.sha256((row['name']+'\0'+row['handle']).encode()).hexdigest()[:24]
