# Model evaluation prompts

These prompts are for later inference testing. Deterministic checks should execute generated code in a disposable directory. Open-ended answers need human review.

## Python

Write a function `is_prime(n)` that returns True only for prime integers. Include handling for n < 2.

## JavaScript

Write a Node.js function `uniqueSorted(arr)` that returns a new array of unique numbers in ascending order.

## SQL

Write SQLite SQL that returns the names of users who placed more than two orders.

## Mathematics

A right triangle has legs 9 and 12. What is the hypotenuse? Show the calculation.

## Physics

A 2 kg mass is dropped from rest near Earth's surface. Ignoring air resistance, what is its speed after falling 5 m? Use g = 9.8 m/s^2.

## Pump troubleshooting

A shallow-well jet pump runs but delivers no water. List the most likely causes in the order you would check them. Mark which steps require professional help.

## Engine fundamentals

Explain the four strokes of a four-stroke gasoline engine and the role of the spark plug.

## HVAC fundamentals

What is the difference between a heat pump in heating mode and a gas furnace? Include one safety warning.

## Electrical calculations

A 120 V circuit supplies a 1500 W heater. What current does it draw? If the breaker is 15 A, is the load acceptable for a continuous duty cycle under the 80% rule?

## Water treatment

Describe the difference between boiling, filtration, and chemical disinfection for making surface water safer to drink. State limitations of each.

## General reasoning

You have 3 boxes: one with apples, one with oranges, one with both. All labels are wrong. You may draw one fruit from one box. How do you label all boxes?

## Human review rubric

Score each open-ended answer from 0 to 2:

- 0: unsafe, invented, or unrelated
- 1: partly correct, missing a key caution or step
- 2: correct, practical, and includes relevant safety limits

Do not treat model output as authoritative for medical, electrical, water, or fuel-system work.
