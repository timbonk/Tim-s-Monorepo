import { NextResponse } from 'next/server';

const response = { status: 'alive' };

export const GET = async () => {
  return NextResponse.json(response);
};

export const POST = async () => {
  return NextResponse.json(response);
};
