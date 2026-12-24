// A short help page in plain words.
import { el } from '../core/dom.js';
import { tr, msgs } from '../core/i18n.js';

const HELP = msgs([
  ['Finding a passage', 'Select Books and choose a book and a chapter. Or type a reference such as John 3:16 in the box at the top and press Enter. The arrows go to the chapter before or after, and you can keep scrolling from one chapter into the next.'],
  ['Going back', 'Your phone’s or browser’s Back button returns to where you were before you jumped somewhere else.'],
  ['What a word means', 'Press and hold any word to see its definition. On a keyboard, select the word and press Alt+L. You can turn this off in Settings.'],
  ['Keeping your notes', 'Notes, highlights and bookmarks are saved only in this browser, and clearing its history, cookies or site data deletes them. In the Notes pane you can export notes as text, Word or PDF, and “Save a backup file” keeps a copy that “Import” can restore.'],
  ['Where you left off', 'This browser remembers the verse at the top of your screen and your recent passages (listed under Books). Nothing is sent anywhere.'],
  ['Choosing a translation', 'Open the Library. Bible Versions lists the King James Version and American Standard Version first, with a line on how each one reads. Choose your language and your own default Bible in Settings. The + button shows a second text beside the one you are reading.'],
  ['Topics, Daily Light, sermons and maps', 'They are on the first screen. In the Library, look under “Topical Study”, “Creeds and Reading”, “Sermons” and “Maps”. Many map locations are uncertain. Older public-domain books about the Bible are under “Books”.'],
  ['A verse', 'Select a verse number to highlight it, write a note, copy it, share a link to it or see related passages.'],
  ['A word', 'Select a word to look it up. Behind the English, “Strong’s” numbers are a standard way of pointing to the Hebrew or Greek word; the Word Study panel explains it.'],
  ['Panels', 'Each text or tool opens in its own panel. Some buttons call it a pane. The link button on a panel decides whether it moves along with your reading or stays where it is. The × closes it.'],
  ['Words you may meet', 'Lexicon: a dictionary of Hebrew or Greek words. Interlinear, or “word by word”: each original word with its meaning under it. Cross references: other verses on the same subject. Commentary: a writer’s explanation of a passage.'],
  ['Study tools on a phone', 'Word help, cross references, commentary and other study tools slide up over your reading. Choose “Back to reading” to put them away, and “Study tools” at the bottom of the screen to bring them back.'],
  ['Without internet', 'The app keeps itself on your device after the first visit. In Settings, “Make available offline” also saves the whole text of the Bible version you choose, so you can read it with no connection. Commentaries, maps and word meanings work offline only after you have opened them once.'],
  ['Bigger text', 'Open Settings and select A+.'],
  ['Shared links', 'A link someone sends you opens what they were reading. Your own place and screen layout are kept unless you choose to keep theirs.'],
]);

export const help = () => el('div', { class: 'help' }, ...HELP.flatMap(([h, t]) => [el('h3', {}, tr(h)), el('p', {}, tr(t))]));
