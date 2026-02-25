import { GeistMono } from 'geist/font/mono';
import { Inter } from 'next/font/google';
import localFont from 'next/font/local';

const inter = Inter({
  subsets: ['latin'],
  variable: '--font-inter',
  display: 'swap',
});

const emilio = localFont({
  src: [
    {
      path: '../assets/fonts/Emilio/Emilio-VariableVF.woff2',
      weight: '100 900',
      style: 'normal',
    },
    {
      path: '../assets/fonts/Emilio/Emilio-ItalicVariableVF.woff2',
      weight: '100 900',
      style: 'italic',
    },
  ],
  variable: '--font-emilio',
  display: 'swap',
});

const generalSans = localFont({
  src: [
    {
      path: '../assets/fonts/GeneralSans/GeneralSans-Light.woff2',
      weight: '300',
      style: 'normal',
    },
    {
      path: '../assets/fonts/GeneralSans/GeneralSans-LightItalic.woff2',
      weight: '300',
      style: 'italic',
    },
    {
      path: '../assets/fonts/GeneralSans/GeneralSans-Regular.woff2',
      weight: '400',
      style: 'normal',
    },
    {
      path: '../assets/fonts/GeneralSans/GeneralSans-Italic.woff2',
      weight: '400',
      style: 'italic',
    },
    {
      path: '../assets/fonts/GeneralSans/GeneralSans-Medium.woff2',
      weight: '500',
      style: 'normal',
    },
    {
      path: '../assets/fonts/GeneralSans/GeneralSans-MediumItalic.woff2',
      weight: '500',
      style: 'italic',
    },
    {
      path: '../assets/fonts/GeneralSans/GeneralSans-Semibold.woff2',
      weight: '600',
      style: 'normal',
    },
    {
      path: '../assets/fonts/GeneralSans/GeneralSans-SemiboldItalic.woff2',
      weight: '600',
      style: 'italic',
    },
    {
      path: '../assets/fonts/GeneralSans/GeneralSans-Bold.woff2',
      weight: '700',
      style: 'normal',
    },
    {
      path: '../assets/fonts/GeneralSans/GeneralSans-BoldItalic.woff2',
      weight: '700',
      style: 'italic',
    },
  ],
  variable: '--font-general-sans',
  display: 'swap',
});

// className string applied to <html> to register all font CSS variables and
// set Inter as the inherited base font-family via inter.className
export const fontClassNames = [
  inter.className,
  inter.variable,
  GeistMono.variable,
  emilio.variable,
  generalSans.variable,
].join(' ');
