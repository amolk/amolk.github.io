---
id: the-line
tale: 8
published: 2026-12-12
report_date: 2030-06-19
dateline: DETROIT, Michigan, United States
outlet: Two Shores Weekly
byline: Agnieszka Wolny
section: Technology
headline: An AI Model Trained on 340,000 Anonymous Home Computers May Now Beat the Big Labs. Nobody Can Say Who Built It.
dek: Federal law requires anyone who trains or runs a powerful AI model to register. The fourth Calloway model finished training this week on home computers linked by an anonymous network. Its volunteers are paid in little more than credit, and they keep coming.
tail: A US model registry meets an anonymous training network that grows stronger with every computer that joins, until Congress starts asking whether the registry is worth keeping
odds: "1 in 40"
valence: weird
---
On Monday morning, a 17-year-old in Southwest Detroit checked his phone before school and found his name in the credits. Calloway 4, an AI model, had finished training overnight, and the network that built it had published the list of everyone who helped, ranked by checked work, under the names they use there. He was number 6,118. For Calloway 5 he wants the top 5,000.

Most nights since January, his bedroom computer has worked on the model. The part doing the work is a graphics card, the chip that does the arithmetic of AI, which he bought second-hand for $900. His mother pays the electric bill. He guesses the card adds about $15 a month.

In return he gets free use of the model, 2.3 billion tokens a month. Tokens are the word fragments an AI model reads and writes. A $20 subscription from one of the big AI companies buys about the same.

He asked to be identified by the name he uses on the network, lugnut, because helping to train Calloway without registering is against federal law.

"It's not about the tokens. Anybody can buy tokens," he said. "My friend only runs his on weekends and his card's old, and he's still in the credits. Nobody owns this one. Nobody can turn it off. And we made it, like, us."

About 340,000 computers helped train Calloway 4, by the network's own count. Nobody knows how many people own them, or how many are in the United States. Commerce does not know who they are, and the network is built so that they cannot identify one another either.

**The line**

The idea of checking who holds an AI model is older than the law. On December 9, 2026, Josh Gottheimer, a New Jersey Democrat, and John Moolenaar, a Michigan Republican, introduced the TRACE Act. It covered certain models tied to China and other countries the government considered a risk. Sites would have had to collect a verified email address and phone number from anyone downloading one, and government ID from anyone uploading one. The bill died with that Congress.

In July 2027, intruders shut down pumps at three water utilities in Ohio and Pennsylvania. They used an open-weight model, meaning one whose files are published for anyone to copy, which they had retrained for the job. When the water pressure fell, about 40,000 people were told to boil their water. In some towns the warning lasted nine days.

That December, Congress put a far broader law in the annual defence bill. It covers open-weight models from any country. A federal test measures how well a model can help with a cyberattack, and Commerce lists every model that scores above a mark known as "the line".

The registry opened in June 2028. Anyone in the United States who trains, keeps or runs a listed model must give the Commerce Department a name and address, and anyone who offers one to others must keep a three-year log of who used it. Training a listed model further counts too. Not registering can bring a civil fine of up to $10,000 for each copy.

**The relays**

Volunteers had trained models together over the internet before, in projects whose members were known. What they could not do was hide. Each computer in a shared training run sends its work to the others, and anyone watching the traffic can see who is talking to whom.

In February 2028, four months before the registry opened, a programmer calling themselves "keel" posted a paper and working code on a public site where researchers share work before it is reviewed. It cut a model into pieces small enough for one home graphics card. Each computer trains its piece alone for hours, then sends a short summary of what it learned. Lugnut's card sends one about four times a night.

The summaries travel through relays, computers that mix everyone's messages together, add decoys, and hold them for random lengths of time, so an observer cannot match a sender to a receiver. Delays like that would cripple ordinary training, in which computers trade results constantly. With exchanges this rare, they hardly matter. The encryption was built to resist future quantum computers, so traffic recorded today cannot be unlocked years from now.

An internet provider can still tell that a household is connected to the relays. It cannot tell what the household is doing there. The same relays carry private messages and shared files, and passing along encrypted traffic is not something the law covers.

A Commerce spokesman said the department does not discuss open investigations. He confirmed that it has not fined anyone for training Calloway.

**Bigger every time**

The first model trained on the network, Calloway 1, appeared in October 2028. It was not built from nothing. The few thousand early contributors, most of them from hacker forums, started from the best open model of the day and improved it slightly, staying well under the line. Calloway 2, the following spring, was better and still under it.

Then word spread through group chats and gaming servers, which is where lugnut first heard of it. People posted screenshots of their rank in the credits, and pooled their cards into teams: a high-school robotics club, a fan server for a racing game, a union local in Flint. 1,140 teams appear in Calloway 4's credits. On the night a run finishes, thousands stay up to watch the last summaries come in. By late 2029 the network had about 140,000 computers, and more computers meant more pieces trained at once. Calloway 3, released in December, came close to the best closed models, the ones AI companies rent out without releasing the files. It cleared the line easily, and Commerce listed it. In January, lugnut's card joined the work on Calloway 4.

Calloway 4 finished training on Sunday night. Its files have not been published yet, so for now it can be used only through the network. Two people who said they had tested it that way described the results. Both asked not to be named, because using an unregistered model may itself be an offence. They said it beat every closed model on most of the standard tests they ran, known as benchmarks. That included the leading test of fixing software bugs. One said it still lost on a widely used test of long research tasks. Neither would share the scores.

The claim is doubted partly because the big labs still train on several times more computing power than the network has.

"How many tries did they give each model to fix the same bug?" asked Priya Menon, 34, who evaluates models for an insurance company in Ann Arbor. "I'd believe 'about the same' today. And honestly, about the same is the news."

She cannot test it herself. Her employer allows only registered models, and nobody can register Calloway 4 until its files are published.

**Who runs it**

The finished model is far too large for any home graphics card. So the network that trained it also runs it. Each question passes along a short chain of volunteer computers, each working one slice of the model. While lugnut is at school, his card works a slice of other people's questions. An answer can take a minute or more, where a data centre takes seconds.

No company or single computer hosts the model. If investigators ever identify a volunteer, a court can order that person to stop. The software hands the slice to another computer.

Volunteers check one another's work by repeating a sample of it. Each month's free tokens are divided in proportion to the work the network accepts from each computer, and answering other people's questions earns credit too. The allowance comes as anonymous digital tickets, each good for a fixed number of tokens. The network records which tickets have been spent, not whose they were.

Everyone else can pay. Under the law, a registered operator may sell access to a listed model without checking whether the people who trained it registered. In January, a Delaware company called Commonwork did exactly that with Calloway 3. The network had published the files in December, and copies spread across file-sharing sites within hours. Commonwork downloaded them, registered with Commerce, and runs its own copy, fast, for business customers who must register too. It logs every customer and every question.

"We can tell you exactly where we got the files," said Commonwork's chief lawyer, Daniel Hruska, 63. "If Congress wanted to ban models with an unknown origin, it could have written that. It didn't."

Commonwork says it will register Calloway 4 as soon as the network publishes it. If investigators asked for its logs, they would find nothing about lugnut's chemistry homework. He asked the volunteers.

**The informant**

The registry still produces fines, just not here. Commerce says it has collected about $11 million, almost all from small businesses running older listed models in a back room. Informants get a quarter of each fine.

Kayla Brzezinski, 20, of Sterling Heights, worked at an orthodontist's office. In 2029 she told Commerce which computer in the office ran an unregistered model. The practice paid $40,000, and she got $10,000. When Calloway 3 crossed the line that December, she joined the network hoping to collect again.

"At work I could walk you right over to the computer," she said. "Here all I got was the address of a relay. I quit looking after about a month."

She kept her card on the network anyway. "Honestly, the chats are nice," she said. "Everybody's up at 3 a.m. cheering for a progress bar." She said she then registered with Commerce as a trainer, which may make her the only legal one. She agreed to be named. "They have my address already," she said. "They mailed me a cheque."

In May, a bipartisan group of House members introduced a bill to repeal the registration requirement. A Senate version followed this month. The sponsors argue that the law now falls only on those who obey it. Registered companies pay to keep the logs, while the strongest open model in the country is used free and unlogged.

Doug Kranz, who ran water treatment at one of the Ohio utilities in 2027, testified against the House bill.

"I'm not going to pretend the registry stopped this thing," he said. "But take the week before we lost pressure. Did somebody ask one of these models about our pumps? If they asked a registered company, there's a name in a log. I'd like to keep that."

On Tuesday evening, lugnut's card started on its next job, the first training run for Calloway 5.

"I asked 4 what 5 is going to be like," he said. "It said it doesn't know yet. Which, fair."

### How we got here
- Dec 2026: The TRACE Act is introduced in the House. It would require verified contact details from people downloading certain foreign-linked AI models, and government ID from people uploading them.
- Jul 2027: Intruders use a retrained open-weight model to shut pumps at three water utilities in Ohio and Pennsylvania.
- Dec 2027: A broader law in the defence bill requires anyone who trains, keeps or runs a listed open-weight model to register.
- Feb 2028: A programmer calling themselves "keel" publishes a method for training models over an anonymous relay network.
- Jun 2028: The registry opens.
- Oct 2028: Calloway 1, trained by a few thousand anonymous volunteers, is released. It is under the line.
- Spring 2029: Calloway 2 improves on it and stays under the line.
- Dec 2029: Calloway 3, trained on about 140,000 computers, comes close to the best closed models and is listed.
- Jan 2030: Commonwork registers to run Calloway 3 and sells access openly.
- May 2030: A bill to repeal the registration requirement is introduced in the House. A Senate version follows in June.
- Jun 2030: Calloway 4 finishes training on about 340,000 computers.

### By the numbers
- 340,000: computers the network says helped train Calloway 4
- 6,118: one Detroit contributor's rank in Calloway 4's credits
- 1,140: teams in the credits
- $11 million: fines Commerce has collected under the registry, mostly from small businesses
- 0: fines Commerce says it has imposed for training Calloway

### What 2026 got wrong
The 2026 proposals put identity checks where a model's files changed hands, on uploads and downloads. Calloway's builders never held the whole model. They traded small pieces through relays, and the finished files appeared all at once, from no one in particular.
