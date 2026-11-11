import Image from 'next/image';

import { cn } from '@/lib/utils';
import freeTheDeskLogo from '@/assets/freethedesk_logo_512x512.png';

/* eslint-disable no-restricted-syntax -- third-party brand colours */
const FTD_BLUE = 'text-[#1a5fa8]';
const FTD_DEEP_BLUE = 'text-[#0b64d6]';
/* eslint-enable no-restricted-syntax */

const SIZES = {
  sm: { px: 22, logo: 'h-[22px] w-[22px]', text: '' },
  lg: { px: 32, logo: 'h-[32px] w-[32px]', text: 'text-lead' },
} as const;

/** "Website by freethedesk", linking out. Sits in the footer and at the foot of the homepage body. */
export function FreethedeskCredit({
  size = 'sm',
  className,
}: {
  size?: keyof typeof SIZES;
  className?: string;
}) {
  const { px, logo, text } = SIZES[size];
  return (
    <a
      href="https://www.freethedesk.com.au/"
      target="_blank"
      rel="noopener noreferrer"
      className={cn(
        'flex items-center gap-3xs transition-opacity hover:opacity-70',
        text,
        className,
      )}
    >
      <span>Website by</span>
      <Image src={freeTheDeskLogo} alt="" width={px} height={px} className={logo} />
      {/* One text node, so a crawler reads one word. Split into coloured spans,
         Google read the anchor as "free the desk". The coloured wordmark is drawn
         from CSS content, which is not text, and is hidden from screen readers. */}
      <span className="sr-only">freethedesk</span>
      <span
        aria-hidden="true"
        className="font-black leading-none tracking-[-0.085em] text-text-primary"
      >
        <span className="before:content-['free']" />
        <span className={`${FTD_BLUE} before:content-['the']`} />
        <span className="before:content-['desk']" />
        <span className={`${FTD_DEEP_BLUE} before:content-['.']`} />
      </span>
    </a>
  );
}
