import { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Check, Copy, Play } from 'lucide-react';
import { Banner, Button, Card, Chip, ColorModeToggle, Logo, StatusDot } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import './Guide.css';

const sections = [
  { id: 'overview', title: 'The challenge format', description: 'Briefs, files, and challenge targets' },
  { id: 'categories', title: 'Challenge categories', description: 'What each type asks of you, and where to practise' },
  { id: 'how-to-play', title: 'How to play', description: 'From account access to a successful submission' },
  { id: 'first-solve', title: 'Your first solve', description: 'A walkthrough for a Docker challenge' },
  { id: 'scoring', title: 'Scores & standings', description: 'Challenge values, hint costs, and rankings' },
  { id: 'rules', title: 'Rules of engagement', description: 'Keep the competition fair for everyone' },
  { id: 'contact', title: 'Need a hand?', description: 'Reporting a problem during the event' },
];

const exampleFlag = 'flag{welcome_to_the_arena}';

const CATEGORIES = [
  { name: 'Web', summary: 'Find and exploit flaws in websites and web APIs, such as injection, broken authentication, and insecure cookies.',
    links: [['PortSwigger Web Security Academy', 'https://portswigger.net/web-security'], ['TryHackMe', 'https://tryhackme.com/']] },
  { name: 'Cryptography', summary: 'Break or misuse ciphers, encodings, and protocols, from classical ciphers to weak RSA and AES setups.',
    links: [['CryptoHack', 'https://cryptohack.org/'], ['Cryptopals', 'https://cryptopals.com/']] },
  { name: 'Forensics', summary: 'Recover evidence from files, disk images, memory dumps, and network captures.',
    links: [['CyberDefenders', 'https://cyberdefenders.org/'], ['picoCTF practice', 'https://play.picoctf.org/practice']] },
  { name: 'OSINT', summary: 'Answer questions using only public information: photos, social media, maps, and records.',
    links: [['OSINT Framework', 'https://osintframework.com/'], ['Bellingcat guides', 'https://www.bellingcat.com/category/resources/how-tos/']] },
  { name: 'Reverse engineering', summary: 'Work out what a compiled program does without its source, usually to recover a hidden key or check.',
    links: [['crackmes.one', 'https://crackmes.one/'], ['pwn.college', 'https://pwn.college/']] },
  { name: 'Binary exploitation', summary: 'Exploit memory bugs such as buffer overflows in a running program to take control of it.',
    links: [['pwn.college', 'https://pwn.college/'], ['OverTheWire', 'https://overthewire.org/wargames/']] },
  { name: 'Steganography', summary: 'Find data hidden inside images, audio, or other ordinary-looking files.',
    links: [['CTF 101', 'https://ctf101.org/'], ['picoCTF practice', 'https://play.picoctf.org/practice']] },
  { name: 'Miscellaneous', summary: 'Puzzles that do not fit elsewhere: scripting, logic, encodings, and Linux skills.',
    links: [['OverTheWire Bandit', 'https://overthewire.org/wargames/bandit/'], ['CTF 101', 'https://ctf101.org/']] },
];

function useGuideNavigation(pageRef, headerReady, signedIn) {
  const { hash, key } = useLocation();
  const [activeSection, setActiveSection] = useState(sections[0].id);

  useEffect(() => {
    const page = pageRef.current;
    const cards = [...page.querySelectorAll('.guide-section')];
    const anchor = cards.find((card) => `#${card.id}` === hash);
    const shellHeader = signedIn ? page.previousElementSibling : null;
    let anchorScrollTop;
    let sectionObserver;
    let activationLine;

    function updateActiveSection() {
      // A fragment near the end can land below the activation line when scrolling is capped.
      if (anchor && window.scrollY === anchorScrollTop) {
        setActiveSection(anchor.id);
        return;
      }
      anchorScrollTop = undefined;
      const atEnd = window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 1;
      const current = atEnd ? cards.at(-1) : cards.findLast((card) => card.getBoundingClientRect().top <= activationLine);
      setActiveSection((current ?? cards[0]).id);
    }

    function observeSections() {
      const shellPosition = shellHeader && getComputedStyle(shellHeader).position;
      const shellHeight = shellPosition === 'sticky' || shellPosition === 'fixed'
        ? shellHeader.getBoundingClientRect().height
        : 0;
      page.style.setProperty('--guide-shell-offset', `${shellHeight}px`);
      const margin = parseFloat(getComputedStyle(cards[0]).scrollMarginBlockStart);
      activationLine = Math.min(Math.ceil(margin) + 1, window.innerHeight - 1);
      const insetBottom = window.innerHeight - activationLine;

      // Watch where each card crosses the reading position below the sticky navigation.
      sectionObserver?.disconnect();
      sectionObserver = new IntersectionObserver(updateActiveSection, {
        rootMargin: `-${activationLine - 1}px 0px -${insetBottom}px 0px`,
      });
      cards.forEach((card) => sectionObserver.observe(card));
    }

    observeSections();
    window.addEventListener('resize', observeSections);
    const headerObserver = new ResizeObserver(observeSections);
    if (shellHeader) headerObserver.observe(shellHeader);
    const endObserver = new IntersectionObserver(updateActiveSection, { threshold: 1 });
    endObserver.observe(page.querySelector('.guide-end'));

    const frame = requestAnimationFrame(() => {
      if (!anchor) return;
      anchor.scrollIntoView({ block: 'start' });
      anchorScrollTop = window.scrollY;
      setActiveSection(anchor.id);
    });

    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener('resize', observeSections);
      headerObserver.disconnect();
      sectionObserver.disconnect();
      endObserver.disconnect();
    };
  }, [pageRef, hash, key, headerReady, signedIn]);

  return activeSection;
}

function GuideContents({ activeSection }) {
  const listRef = useRef(null);

  useEffect(() => {
    const list = listRef.current;
    if (list.scrollWidth <= list.clientWidth) return;
    const link = list.querySelector('[aria-current="location"]');
    const listBounds = list.getBoundingClientRect();
    const linkBounds = link.getBoundingClientRect();
    if (linkBounds.left < listBounds.left || linkBounds.right > listBounds.right) {
      list.scrollLeft += linkBounds.left - listBounds.left - (list.clientWidth - linkBounds.width) / 2;
    }
  }, [activeSection]);

  return (
    <Card as="nav" className="guide-toc" aria-label="On this page">
      <p className="guide-toc-title" aria-hidden="true">On this page</p>
      <ul ref={listRef}>
        {sections.map(({ id, title }) => (
          <li key={id}>
            <Link to={`#${id}`} aria-current={id === activeSection ? 'location' : undefined}>{title}</Link>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function GuideSection({ index, children }) {
  const { id, title, description } = sections[index];
  return (
    <Card id={id} className="guide-section" aria-labelledby={`${id}-title`}>
      <header className="guide-section-heading">
        <span className="guide-section-number" aria-hidden="true">{String(index + 1).padStart(2, '0')}</span>
        <div>
          <h2 id={`${id}-title`}>{title}</h2>
          <p>{description}</p>
        </div>
      </header>
      <div className="guide-section-body">{children}</div>
    </Card>
  );
}

function GuideLink({ to, children }) {
  return <Link to={to} className="guide-inline-link">{children}</Link>;
}

function PreviewStep({ title, description, children }) {
  return (
    <li>
      <h3>{title}</h3>
      <p>{description}</p>
      <Card as="div" className="guide-preview">{children}</Card>
    </li>
  );
}

function FirstSolve() {
  return (
    <>
      <p>Follow this example with Welcome Web, a fictional 50-point Docker challenge.</p>
      <ol className="guide-walkthrough">
        <PreviewStep title="Open the challenge" description="In Challenges, choose Welcome Web and read its brief.">
          <div className="guide-preview-row">
            <Chip>Web</Chip>
            <span>50 pts</span>
          </div>
          <strong>Welcome Web</strong>
          <div className="guide-preview-row">
            <span className="guide-preview-meta">Live instance</span>
            <Button disabled>Open challenge</Button>
          </div>
        </PreviewStep>
        <PreviewStep title="Start your instance" description="In Challenge instance, select Start instance to launch your private copy.">
          <div className="guide-preview-row">
            <strong>Challenge instance</strong>
            <StatusDot>Stopped</StatusDot>
          </div>
          <div className="guide-preview-well">
            <small>Connection details appear once the instance is running.</small>
            <Button disabled><Play size={16} strokeWidth={1.5} aria-hidden="true" /> Start instance</Button>
          </div>
        </PreviewStep>
        <PreviewStep title="Open the connection" description="When the instance is Running, open the connection link shown on the challenge page.">
          <div className="guide-preview-row">
            <strong>Challenge instance</strong>
            <StatusDot tone="primary">Running</StatusDot>
          </div>
          <div className="guide-preview-well">
            <code className="guide-connection">https://instance.example</code>
            <Button variant="icon" aria-label="Copy connection" disabled><Copy size={16} strokeWidth={1.5} aria-hidden="true" /></Button>
          </div>
        </PreviewStep>
        <PreviewStep title="Find the flag" description="The practice brief asks you to read the flag displayed in the instance’s welcome panel. Copy the full flag, including its braces.">
          <strong>Welcome Web</strong>
          <div className="guide-preview-well">
            <code>{exampleFlag}</code>
          </div>
        </PreviewStep>
        <PreviewStep title="Paste and submit" description="Return to the challenge page, paste the flag into the Flag field, and select Submit flag.">
          <strong>Submit your flag</strong>
          <div className="guide-preview-row guide-flag-row">
            <label>
              Flag
              <input value={exampleFlag} disabled />
            </label>
            <Button disabled>Submit flag</Button>
          </div>
        </PreviewStep>
        <PreviewStep title="See your points" description="A successful submission marks the challenge as solved and shows the points you earned.">
          <Banner tone="success" icon={Check} title="Solved" role="note">Flag accepted. You earned 50 points.</Banner>
        </PreviewStep>
      </ol>
    </>
  );
}

function GuideCallToAction({ user }) {
  return (
    <Card accent className="guide-cta" aria-labelledby="guide-cta-title">
      <h2 id="guide-cta-title">Ready to connect?</h2>
      <p>Start with the brief. Take notes. Check the response to each submission.</p>
      <dl>
        <div><dt>Challenge files</dt><dd>Download from the challenge page.</dd></div>
        <div><dt>Containers</dt><dd>Start an instance where available.</dd></div>
        <div><dt>Paid hints</dt><dd>The cost is shown before you unlock.</dd></div>
      </dl>
      <div className="guide-cta-actions">
        <Button to={user ? '/challenges/' : '/login?next=%2Fchallenges%2F'}>
          {user ? 'Open challenges' : 'Sign in to compete'}
        </Button>
        <Button variant="outline" to="/">Back to home</Button>
      </div>
    </Card>
  );
}

export default function Guide() {
  const { session, user, error } = useAuth();
  const event = session?.event;
  const headerReady = Boolean(session || error);
  const signedIn = Boolean(user);
  const pageRef = useRef(null);
  const activeSection = useGuideNavigation(pageRef, headerReady, signedIn);
  const eventName = event?.name || 'CyberArena';
  const firstBloodBonus = event?.first_blood_bonus ?? 0;

  useEffect(() => {
    const previousTitle = document.title;
    document.title = `Rules & guide - ${eventName}`;
    return () => { document.title = previousTitle; };
  }, [eventName]);

  return (
    <div className="guide-page" ref={pageRef} data-custom-background={event?.background_css ? '' : undefined}>
      {headerReady && !signedIn && (
        <header className="guide-topbar">
          <div className="guide-container guide-topbar-inner">
            <Link to="/" className="guide-wordmark" aria-label="CyberArena home">
              <Logo height={28} />
            </Link>
            <div className="guide-topbar-actions">
              <ColorModeToggle compact />
              <Button to="/login">Sign in</Button>
            </div>
          </div>
        </header>
      )}
      <main className="guide-container guide-main">
        <header className="guide-intro">
          <p className="guide-eyebrow">CyberArena / Field guide</p>
          <h1>Before your first flag.</h1>
          <p>How to compete, how scoring works, and the rules that keep the event fair.</p>
        </header>
        <div className="guide-layout">
          <GuideContents activeSection={activeSection} />
          <div className="guide-sections">
            <GuideSection index={0}>
              <p>Each challenge gives you a problem to investigate. Your goal is to find a flag and submit it on the challenge page.</p>
              <p>Some challenges include downloadable files. Others provide a website, network service, or an isolated container. Read the challenge brief for connection details and any limits.</p>
              {event?.act_system && <p>Story progression is enabled for this event. Complete the required challenges to unlock the next act.</p>}
              <GuideLink to="/challenges/">Explore the challenges</GuideLink>
            </GuideSection>
            <GuideSection index={1}>
              <p>Every challenge is tagged with a category. Each one tests a different skill. The links lead to free places to learn and practise.</p>
              <dl className="guide-categories">
                {CATEGORIES.map(({ name, summary, links }) => (
                  <div key={name}>
                    <dt>{name}</dt>
                    <dd>
                      <p>{summary}</p>
                      <p className="guide-category-links">
                        {links.map(([label, href], i) => (
                          <span key={href}>{i > 0 && ' · '}<a href={href} target="_blank" rel="noopener noreferrer">{label}</a></span>
                        ))}
                      </p>
                    </dd>
                  </div>
                ))}
              </dl>
              <p>New to CTFs in general? <a href="https://picoctf.org/" target="_blank" rel="noopener noreferrer">picoCTF</a>, <a href="https://tryhackme.com/" target="_blank" rel="noopener noreferrer">TryHackMe</a> and <a href="https://overthewire.org/wargames/" target="_blank" rel="noopener noreferrer">OverTheWire</a> are good places to start.</p>
            </GuideSection>
            <GuideSection index={2}>
              <ol className="guide-checklist" role="list">
                <li><strong>Set up your account.</strong><p>Sign in with your VIT Google Workspace account.</p></li>
                <li><strong>Read the brief.</strong><p>Choose a challenge, download its files or open its connection, and investigate locally.</p></li>
                <li><strong>Submit the flag.</strong><p>Paste the flag into the challenge submission form. The result confirms whether it was accepted and shows any points earned.</p></li>
              </ol>
              <GuideLink to="#rules">Read the event rules</GuideLink>
            </GuideSection>
            <GuideSection index={3}><FirstSolve /></GuideSection>
            <GuideSection index={4}>
              <p>Challenge values appear on each challenge. Static challenges keep their value. Dynamic challenges can decrease in value as more participants solve them.</p>
              <p>For dynamic challenges, your total reflects the current value of previous solves. Unlocking a paid hint deducts its displayed cost. Check the cost before confirming.</p>
              {firstBloodBonus > 0 && <p>The first participant to solve a challenge earns <strong>{firstBloodBonus} bonus {firstBloodBonus === 1 ? 'point' : 'points'}</strong> for first blood.</p>}
              <p>The leaderboard ranks participants and excludes administrators.</p>
              {user && (event?.scoreboard_visible || user.is_admin) && <GuideLink to="/scoreboard/">Open the leaderboard</GuideLink>}
            </GuideSection>
            <GuideSection index={5}>
              <ul className="guide-rules">
                <li><strong>Stay in scope.</strong> Attack only the targets explicitly provided by a challenge. Do not attack the event infrastructure.</li>
                <li><strong>Submit your own flags.</strong> Play individually and submit flags you find.</li>
                <li><strong>Respect submission limits.</strong> Do not automate spam submissions. Challenge limits and rate limits apply.</li>
                <li><strong>Follow organiser decisions.</strong> Rule violations can lead to penalties or disqualification. The organisers&apos; decisions are final.</li>
              </ul>
            </GuideSection>
            <GuideSection index={6}>
              <p>Contact the organisers through the event&apos;s official communication channel. Include the challenge name, what happened, and the time of the issue so they can investigate.</p>
              <p>Event announcements appear in the notification menu when you are signed in.</p>
            </GuideSection>
            <GuideCallToAction user={user} />
          </div>
        </div>
      </main>
      <div className="guide-end" aria-hidden="true" />
    </div>
  );
}
