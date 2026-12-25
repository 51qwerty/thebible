// What people type when they are in danger. A topic is otherwise found only by its exact title or keyword, so these
// are looked for anywhere in what was typed, and lead to the page that gives help first. The page is the site's own
// (content/guide/find-help); nothing here is shown to a reader.
import { norm } from './dom.js';

// Matched against the typed text in lower case, without apostrophes or punctuation ("don't" is "dont").
const PAGES = {
  suicide: [
    /\b(kill|killing|hang|hanging|cut|cutting|hurt|hurting|harm|harming) (my ?self)\b/,
    /\b(want|wants|wanted|wanting|going|ready) to (die|be dead|end it)\b/,
    /\b(wanna|gonna) (die|be dead|end it)\b/,
    /\bwish (i|to) (was|were|could|be)? ?(dead|die)\b/,
    /\bbetter off (dead|without me)\b/,
    /\bsuicid(e|al)\b/,
    /\b(end|ending|take|taking) (my|my own) life\b/,
    /\bend(ing)? it all\b/,
    /\b(dont|do not) (want|wanna)( to)? (live|be alive|be here( any ?more)?|wake up|exist)\b/,
    /\b(no reason|nothing) (to|left to) live\b/,
    /\bcant go on\b/,
    /\bself ?harm(ing)?\b/,
    /\bkms\b/,
  ],
  abuse: [
    /\bdomestic (violence|abuse)\b/,
    /\b(sexual|physical|emotional|child|spousal|elder) abuse\b/,
    /\b(husband|wife|partner|boyfriend|girlfriend|dad|daddy|mom|mum|mother|father|stepdad|stepfather|stepmom|brother|sister|uncle|aunt|grandpa|grandma|teacher|pastor|boss|he|she|someone|somebody) (is |keeps |has been )?(hit|hits|hitting|beat|beats|beating|hurt|hurts|hurting|abuse|abuses|abusing|abused|chokes|choked|choking|raped|molested|threatens|threatening)( to (hit|hurt|kill))? (me|us|my (child|children|kids))\b/,
    /\b(i am|im|ive been|i have been|i was|being) (being )?(abused|beaten|hit|bullied|raped|molested|sexually assaulted|assaulted)\b/,
    /\b(raped|molested|abused) me\b/,
  ],
};

// -> 'suicide', 'abuse' or null
export function crisisPage(text) {
  const q = norm(text).replace(/'/g, '').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  return Object.keys(PAGES).find((page) => PAGES[page].some((re) => re.test(q))) || null;
}
