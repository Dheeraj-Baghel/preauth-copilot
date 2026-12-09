"use client";

import { MotionConfig, motion, useScroll, useSpring, type Variants } from "motion/react";

const EASE = [0.22, 1, 0.36, 1] as const;

// People who ask their device for less motion get fades only, no movement.
export function MotionRoot({ children }: { children: React.ReactNode }) {
  return <MotionConfig reducedMotion="user">{children}</MotionConfig>;
}

// Fades and lifts its content into place the first time it scrolls into view.
export function Reveal({ children, className, delay = 0 }: { children: React.ReactNode; className?: string; delay?: number }) {
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y: 24 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-60px" }}
      transition={{ duration: 0.6, ease: EASE, delay }}
    >
      {children}
    </motion.div>
  );
}

const GROUP: Variants = { hidden: {}, show: { transition: { staggerChildren: 0.1 } } };
const ITEM: Variants = {
  hidden: { opacity: 0, y: 24 },
  show: { opacity: 1, y: 0, transition: { duration: 0.55, ease: EASE } },
};

// A group whose items appear one after another.
export function Stagger({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <motion.div className={className} variants={GROUP} initial="hidden" whileInView="show" viewport={{ once: true, margin: "-60px" }}>
      {children}
    </motion.div>
  );
}

export function StaggerItem({ children, className, lift }: { children: React.ReactNode; className?: string; lift?: boolean }) {
  return (
    <motion.div className={className} variants={ITEM} whileHover={lift ? { y: -5 } : undefined}>
      {children}
    </motion.div>
  );
}

// A thin bar under the top bar that fills as the page is read.
export function ScrollProgress() {
  const { scrollYProgress } = useScroll();
  const scaleX = useSpring(scrollYProgress, { stiffness: 140, damping: 30 });
  return <motion.div aria-hidden style={{ scaleX }} className="absolute inset-x-0 -bottom-px h-0.5 origin-left bg-emerald-600" />;
}
