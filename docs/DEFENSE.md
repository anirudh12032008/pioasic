# Fifty questions a chip designer would ask

No answers here on purpose. If I cannot answer one from memory, I do not understand my own entry yet.

## Architecture
1. Why four engines and not three or eight? What number did the area data give you for each?
2. The instruction memory costs 127,500 µm² and only 53,000 of that is storage. Where does the rest go, and what did you consider to shrink it?
3. Why is the memory shared between engines when private banks would need smaller read multiplexers?
4. You rejected SRAM. What exactly would have to be true for you to accept it, and what would then change in the instruction set?
5. Why 16-bit instructions when the memory is flip-flops and could be any width?
6. What can a PRU-style CPU do that your engines cannot? Give a protocol where that matters.
7. Why is side-set not optional per instruction? What did that cost, and in which program?
8. Why does every engine get its own CRC register and not one shared unit?
9. What is the longest combinational path you expect, and why did you not add the fetch register described in the study?
10. If timing fails at 60 MHz, what do you lose at 48 MHz and what survives?

## Instruction set
11. Walk through `waitt change pin 0` clock by clock. When is the reference value taken?
12. What happens if an edge and a timer expiry arrive on the same tick? Is that a bug or a definition?
13. Why do the CRC and run counter only see one bit per shift instruction?
14. What does `jmp x--` do when X is already zero? Where does the USB program depend on that?
15. An engine executes an illegal word. List everything that changes and everything that does not.
16. Why is there no `out exec`? What did the original PIO use it for?
17. How does an open-drain pin work in your pin logic, and why is it a pin setting and not a program trick?
18. Two engines write the same pin in the same clock. Who wins, and why that order?
19. How is "all ones" defined for a 16-bit CRC in a 32-bit register?
20. Which encodings are still unassigned, and what do they do today?

## The programs
21. In the USB receiver, how are NRZI decoding and clock recovery the same mechanism?
22. Where do the constants 44, 46 and 34 in the USB program come from? Derive one.
23. Why does the USB program wait 7 extra ticks before testing for SE0?
24. How does the host know how many bits a USB packet had?
25. Your I2C program meets the 400 kHz low and high times by how much? What sets the margin?
26. What does the I2C program do on a NACK? Is that the right behaviour?
27. Why is UART TX six instructions when the RP2040 version is four?
28. How does one SPI program serve both CPOL settings?
29. What limits SPI read speed to about 5 MHz, and how could a program go faster?
30. Which protocol would be hardest to add now, and what is missing for it?

## Verification
31. The RTL and the model agree on five million clocks. Both were written by the same author. What does the agreement prove and what does it not?
32. Why is replaying recorded inputs a valid lockstep, given that the inputs depend on the outputs?
33. What is compared at gate level, and what can no longer be compared?
34. What does "proved by induction" give you that a long random run does not?
35. Your host proof says 68 clocks "from any state". Which states does that include that simulation would never reach?
36. Inside the engine proof, the FIFO's contract is asserted. Why did it matter that it was not assumed?
37. Pick a surviving mutant. Is it equivalent, or is it a hole in the tests?
38. Which technique caught mutants that no other technique caught?
39. Coverage is 201 of 201. Who chose the 201, and what is not in the list?
40. How do you know the device stand-ins are right, when they also came from the same author?

## Physical and system
41. What does precheck check, and what does it not?
42. Why an asynchronous reset with a synchroniser? What would a synchronous reset have cost?
43. What is the real area of 8x4 tiles, and why is it not 1.0 mm²?
44. Only four routing metals are available. How does that change your expectations for the first hardening run?
45. What is your cut order if utilisation is too high, and what does each cut cost the user?
46. Host SPI writes work at clk/4 but reads do not. Why, and what rate do you recommend on the demo board?
47. What happens to a running program when the design is deselected on the shuttle?
48. The TX pin is low from reset until a program sets it high. What does a UART receiver see, and what should the host do about it?
49. Which of your claims are simulation only, and which would silicon most likely contradict first?
50. Which parts of this entry did you write, which did you review, and which could you rewrite without help?
