"""Build 20 new math + 20 new code tasks (ids 21-40) and reuse the 20 new digest tasks (renamed digest_21..40).
Answers are computed in code; code references are checked against their own tests by the harness verifier."""
import json, sys, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
M = [  # (difficulty, prompt, answer expression)
 ('easy', 'A bakery sells 14 trays of rolls with 12 rolls per tray and then sells 9 single rolls. How many rolls were sold?', 14*12+9),
 ('easy', 'A tank holds 250 liters. It is drained at 8 liters per minute for 17 minutes. How many liters remain?', 250-8*17),
 ('easy', 'A course has 6 modules of 45 minutes and one 30-minute exam. How many minutes is the course in total?', 6*45+30),
 ('easy', 'Tickets cost 23 credits each. A group buys 9 tickets and uses a 15-credit voucher. What do they pay?', 23*9-15),
 ('easy', 'A printer prints 38 pages per minute. How many pages does it print in 12 minutes?', 38*12),
 ('easy', 'A shelf has 7 rows with 16 books each. 19 books are lent out. How many books remain on the shelf?', 7*16-19),
 ('medium', 'A cyclist rides 18 km per hour for 2.5 hours and then 12 km per hour for 1.5 hours. How many km in total?', 18*2.5+12*1.5),
 ('medium', 'A store marks a 80-credit jacket up by 25 percent, then gives a 10 percent discount on the new price. What is the final price?', 80*1.25*0.9),
 ('medium', 'A team of 5 people each review 34 files per day for 6 days, but 27 reviews are rejected. How many reviews are accepted?', 5*34*6-27),
 ('medium', 'A garden is 24 m long and 15 m wide. A 2 m wide path runs along the inside of all four edges. What area in square meters is left inside the path?', (24-4)*(15-4)),
 ('medium', 'A recipe uses 3 eggs per 4 servings. How many eggs are needed for 28 servings?', 3*28/4),
 ('medium', 'A data job processes 1,200 records per minute. How many minutes does it take to process 75,000 records?', 75000/1200),
 ('medium', 'A worker earns 22 credits per hour for the first 40 hours and 33 credits per hour after that. How much for 46 hours?', 22*40+33*6),
 ('medium', 'The mean of five scores is 72. Four of the scores are 65, 80, 70 and 75. What is the fifth score?', 72*5-(65+80+70+75)),
 ('hard', 'A warehouse has 360 boxes. One sixth are damaged. Of the undamaged boxes, 40 percent are shipped on Monday and one half of the rest on Tuesday. How many undamaged boxes remain after Tuesday?', (360-60)*0.6/2),
 ('hard', 'A loan of 2,000 credits grows by 5 percent per year, compounded yearly. What is the balance after 3 years?', 2000*1.05**3),
 ('hard', 'Pump A fills a pool in 6 hours and pump B fills it in 3 hours. Working together, how many hours do they take?', 1/(1/6+1/3)),
 ('hard', 'A train leaves at 09:40 and travels 315 km at 90 km per hour. How many minutes after 09:00 does it arrive?', 40+315/90*60),
 ('hard', 'A population of 4,800 decreases by 15 percent, then increases by 20 percent. What is the final population?', 4800*0.85*1.2),
 ('hard', 'A rectangle has perimeter 54 cm and its length is twice its width. What is its area in square cm?', 18*9),
]
C = [  # (difficulty, name, signature, docstring, reference body, public args, hidden args, preserve_inputs)
 ('easy','count_positive','count_positive(values)','Return how many numbers in values are strictly greater than 0. Do not mutate values.','return sum(1 for x in values if x > 0)',[[[1,-2,3]],[[0,0]]],[[[]],[[-1]],[[5,5,0]],[[0.5,-0.5]],[[10]],[[-3,-2,7,8]]],True),
 ('easy','last_word','last_word(text)','Return the last whitespace-separated word of text, or an empty string if there are no words.','parts = text.split()\n    return parts[-1] if parts else ""',[['hello big world'],['one']],[[''],['   '],['a b '],['tab\there'],['x  y  z'],['end.']],False),
 ('easy','clamp','clamp(value, low, high)','Return value limited to the inclusive range low..high. If low > high, swap them first.','if low > high:\n        low, high = high, low\n    return max(low, min(high, value))',[[5,0,10],[-3,0,10]],[[15,0,10],[5,10,0],[0,0,0],[7,7,9],[-1,-5,-2],[3,4,4]],False),
 ('easy','even_squares','even_squares(values)','Return a new list with the squares of the even integers in values, in order. Do not mutate values.','return [x*x for x in values if x % 2 == 0]',[[[1,2,3,4]],[[5]]],[[[]],[[0]],[[-2,3]],[[2,2]],[[7,9,10]],[[-4,-3,-2]]],True),
 ('easy','initials','initials(name)','Return the uppercase first letters of each whitespace-separated word in name joined with no separator.','return "".join(w[0].upper() for w in name.split())',[['ada lovelace'],['Grace Brewster Hopper']],[[''],['x'],['  two   spaces '],['élan vital'],['a b c d'],['UPPER lower']],False),
 ('easy','safe_divide','safe_divide(a, b)','Return a / b, or None when b is 0.','return None if b == 0 else a / b',[[6,3],[1,0]],[[0,5],[-9,3],[7,2],[0,0],[5,-2],[1,4]],False),
 ('medium','run_lengths','run_lengths(text)','Return a list of [char, count] pairs for consecutive runs of the same character in text.','out = []\n    for ch in text:\n        if out and out[-1][0] == ch:\n            out[-1][1] += 1\n        else:\n            out.append([ch, 1])\n    return out',[['aaab'],['abc']],[[''],['a'],['aabbaa'],['zzzz'],['ab  b'],['1122']],False),
 ('medium','second_largest','second_largest(values)','Return the second largest distinct value in values, or None if there are fewer than two distinct values. Do not mutate values.','d = sorted(set(values))\n    return d[-2] if len(d) >= 2 else None',[[[3,1,2]],[[5,5]]],[[[]],[[1]],[[4,4,3]],[[-1,-2,-3]],[[2,9,9,7]],[[0,0,1]]],True),
 ('medium','merge_counts','merge_counts(a, b)','Given two dicts mapping keys to integer counts, return a new dict with counts summed per key. Do not mutate the inputs.','out = dict(a)\n    for k, v in b.items():\n        out[k] = out.get(k, 0) + v\n    return out',[[{'x':1},{'x':2,'y':3}],[{},{}]],[[{'a':1},{}],[{},{'b':2}],[{'a':-1},{'a':1}],[{'k':5,'j':1},{'j':1}],[{'p':0},{'q':0}],[{'m':3},{'m':3,'n':4}]],True),
 ('medium','rotate_left','rotate_left(values, k)','Return a new list rotated left by k positions; k may exceed the length or be negative (rotate right). Empty list returns empty list. Do not mutate values.','if not values:\n        return []\n    k %= len(values)\n    return values[k:] + values[:k]',[[[1,2,3,4],1],[[1,2,3],3]],[[[],5],[[1],7],[[1,2,3],-1],[[1,2,3,4,5],7],[[9,8],0],[[1,2,3],-4]],True),
 ('medium','is_balanced','is_balanced(text)','Return True if the brackets ()[]{} in text are balanced and properly nested; ignore all other characters.','pairs = {")": "(", "]": "[", "}": "{"}\n    stack = []\n    for ch in text:\n        if ch in "([{":\n            stack.append(ch)\n        elif ch in pairs:\n            if not stack or stack.pop() != pairs[ch]:\n                return False\n    return not stack',[['(a[b]{c})'],['(]']],[[''],['('],[')('],['{[()]}x'],['([)]'],['no brackets']],False),
 ('medium','chunk','chunk(values, size)','Return a list of consecutive sublists of length size (the last may be shorter). Raise ValueError if size < 1. Do not mutate values.','if size < 1:\n        raise ValueError("size")\n    return [values[i:i+size] for i in range(0, len(values), size)]',[[[1,2,3,4,5],2],[[],3]],[[[1],1],[[1,2,3],5],[[1,2,3,4],2],[[1,2,3],3],[[0,0,0,0],3],[[7,8],1]],True),
 ('medium','word_freq_top','word_freq_top(text)','Return the most frequent lowercase word in text (words are whitespace-separated, compare case-insensitively). Break ties by the earliest first occurrence. Return None for no words.','words = text.lower().split()\n    if not words:\n        return None\n    counts = {}\n    for w in words:\n        counts[w] = counts.get(w, 0) + 1\n    best = max(counts.values())\n    for w in words:\n        if counts[w] == best:\n            return w',[['b a B a b'],['solo']],[[''],['x y'],['Cat cat DOG dog dog'],['a a b b'],['   '],['Z z z Y']],False),
 ('hard','interval_union_length','interval_union_length(intervals)','Given a list of [start, end] integer pairs with start <= end, return the total length covered by their union. Do not mutate intervals.','total = 0\n    cur = None\n    for s, e in sorted(intervals):\n        if cur is None or s > cur[1]:\n            if cur:\n                total += cur[1] - cur[0]\n            cur = [s, e]\n        else:\n            cur[1] = max(cur[1], e)\n    if cur:\n        total += cur[1] - cur[0]\n    return total',[[[[1,3],[2,5]]],[[[0,1],[4,6]]]],[[[]],[[[1,1]]],[[[5,9],[1,2],[2,4]]],[[[0,10],[2,3]]],[[[-3,-1],[-2,2]]],[[[1,2],[2,3],[3,4]]]],True),
 ('hard','spiral_order','spiral_order(matrix)','Return the elements of a rectangular list-of-lists matrix in clockwise spiral order starting top-left. Empty matrix or empty rows return []. Do not mutate matrix.','out = []\n    m = [row[:] for row in matrix]\n    while m and m[0]:\n        out += m.pop(0)\n        if m and m[0]:\n            for row in m:\n                out.append(row.pop())\n        if m:\n            out += m.pop()[::-1]\n        if m and m[0]:\n            for row in m[::-1]:\n                out.append(row.pop(0))\n    return out',[[[[1,2],[3,4]]],[[[1,2,3]]]],[[[]],[[[]]],[[[1],[2],[3]]],[[[1,2,3],[4,5,6],[7,8,9]]],[[[1,2,3,4],[5,6,7,8]]],[[[1,2],[3,4],[5,6]]]],True),
 ('hard','longest_unique_substring','longest_unique_substring(text)','Return the length of the longest substring of text with no repeated characters.','best = start = 0\n    seen = {}\n    for i, ch in enumerate(text):\n        if ch in seen and seen[ch] >= start:\n            start = seen[ch] + 1\n        seen[ch] = i\n        best = max(best, i - start + 1)\n    return best',[['abcabcbb'],['bbbb']],[[''],['a'],['pwwkew'],['abba'],['dvdf'],['tmmzuxt']],False),
 ('hard','parse_duration','parse_duration(text)','Parse a duration like "1h30m", "45s", or "2h5s" (units h, m, s, each at most once, in that order) into total seconds. Return None for an empty or invalid string.','import re\n    m = re.fullmatch(r"(?:(\\d+)h)?(?:(\\d+)m)?(?:(\\d+)s)?", text)\n    if not text or not m:\n        return None\n    h, mi, s = (int(g) if g else 0 for g in m.groups())\n    return h*3600 + mi*60 + s',[['1h30m'],['45s']],[[''],['2h5s'],['10m'],['1h1m1s'],['5x'],['1m1h']],False),
 ('hard','group_anagrams_count','group_anagrams_count(words)','Return the number of distinct anagram groups among words (case-insensitive). Do not mutate words.','return len({"".join(sorted(w.lower())) for w in words})',[[['listen','silent','enlist','google']],[[]]],[[['a']],[['ab','BA','abc']],[['x','y','z']],[['Tea','eat','ate','tan']],[['','']],[['aa','a']]],True),
 ('hard','matrix_transpose','matrix_transpose(matrix)','Return the transpose of a rectangular list-of-lists matrix as a new list of lists. An empty matrix returns []. Do not mutate matrix.','return [list(r) for r in zip(*matrix)]',[[[[1,2],[3,4]]],[[[1,2,3]]]],[[[]],[[[1]]],[[[1],[2]]],[[[1,2,3],[4,5,6]]],[[[0,0],[0,0]]],[[[5,6]]]],True),
 ('hard','next_bigger_permutation','next_bigger_permutation(n)','Return the smallest integer greater than the non-negative integer n that uses exactly the same digits, or -1 if none exists.','d = list(str(n))\n    i = len(d) - 2\n    while i >= 0 and d[i] >= d[i+1]:\n        i -= 1\n    if i < 0:\n        return -1\n    j = len(d) - 1\n    while d[j] <= d[i]:\n        j -= 1\n    d[i], d[j] = d[j], d[i]\n    d[i+1:] = reversed(d[i+1:])\n    return int("".join(d))',[[12],[21]],[[0],[513],[2017],[111],[1234],[4321]],False),
]
def run_ref(src, name, args):
    ns = {}; exec(src, ns); return ns[name](*json.loads(json.dumps(args)))
tasks = []
for i, (d, p, a) in enumerate(M, 21):
    a = round(a, 6); a = int(a) if float(a).is_integer() else a
    tasks.append(dict(id=f'math_{i}', category='math', difficulty=d, prompt=p, answer=a, abs_tol=0.01 if isinstance(a, float) else 1e-6, rel_tol=1e-9, reference=f'Answer: {a}'))
for i, (d, name, sig, doc, body, pub, hid, pres) in enumerate(C, 21):
    src = f'def {sig}:\n    {body}\n'
    mk = lambda args: [dict(args=x, expected=run_ref(src, name, x)) for x in args]
    tasks.append(dict(id=f'code_{i}', category='code', difficulty=d, prompt='Implement the specified Python function. Handle all edge cases in the contract.',
                      function=name, signature=sig, docstring=doc, preserve_inputs=pres, public_tests=mk(pub), hidden_tests=mk(hid), reference=f'```python\n{src}```'))
digest_path = os.environ.get('DIGEST_TASKS')
if not digest_path:
    raise SystemExit('Set DIGEST_TASKS to the source digest task JSONL file.')
dig = [json.loads(l) for l in Path(digest_path).read_text().splitlines() if l.strip()]
for i, t in enumerate(dig, 21):
    t = dict(t); t['source_id'] = t['id']; t['id'] = f'digest_{i}'; tasks.append(t)
out = Path(__file__).with_name('suite_v2_extra.jsonl')
out.write_text(''.join(json.dumps(t, ensure_ascii=False) + '\n' for t in tasks))
print(len(tasks), 'tasks ->', out)
