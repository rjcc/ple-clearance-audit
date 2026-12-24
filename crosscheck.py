# Compare the JavaScript implementation against an independent integer-ratio reference.
import json
from fractions import Fraction
from random import Random
from decimal import Decimal
from pathlib import Path
from subprocess import run

packages = {
    'A': ('1.0725', [['821.743','19.4875'],['13.0924','874.555'],['246.908','78.12345'],['99.394','93.475'],['-17.342','16.912'],['486.517','82.317']]),
    'B': ('0.9637', [['1458.295','7.48793'],['572.942','120.9225'],['-93.088','47.8632'],['381.046','192.014'],['60.797','83.1025'],['9.5124','6653.12']]),
}

def oracle(factor, rows):
    cents = 100 * Fraction(factor) * sum(Fraction(q)*Fraction(r) for q,r in rows)
    integer = int(abs(cents)+Fraction(1,2))
    return ('-' if cents < 0 and integer else '') + f'{integer//100}.{integer%100:02}'

rng = Random(12242026)
def fixed_input():
    return str(Decimal(rng.randint(100001,99999999)).scaleb(-5))
for tag, factor in [('C','1.032675'),('D','0.975125')]:
    rows = [[('-' if i==4 else '')+fixed_input(),fixed_input()] for i in range(8)]
    packages[tag] = (factor,rows)

rng = Random(20261224)
def signed_text():
    scale = rng.randrange(9)
    value = rng.randrange(-(10**(10+scale)-1), 10**(10+scale))
    return format(Decimal(value).scaleb(-scale),'f')

for index in range(1200):
    packages[str(index)] = (signed_text(),[[signed_text(),signed_text()] for _ in range(1+index%32)])
cases = [[json.dumps(pairs),multiplier] for multiplier,pairs in packages.values()]
runner = """
import {sum_products} from './sum-products.mjs';
import fs from 'node:fs';
const inputs = JSON.parse(fs.readFileSync(0,'utf8'));
console.log(JSON.stringify(inputs.map(args=>sum_products(...args))));
"""
actual = json.loads(run(['node','--input-type=module','-e',runner],cwd=Path(__file__).parent,
                        text=True,input=json.dumps(cases),check=True,capture_output=True).stdout)
if len(actual) != len(packages):
    raise AssertionError('Missing calculator output')
for (label,(m,p)),out in zip(packages.items(),actual):
    expected = oracle(m,p)
    if out!=expected:
        raise AssertionError((label,expected,out))
    if label in ('A','B','C','D'):
        print(label,expected)
print(f'{len(actual)} signed totals agree with the independent reference')
