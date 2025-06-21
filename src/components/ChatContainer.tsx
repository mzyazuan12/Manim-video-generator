import React from 'react';
import { ChatHeader } from './ChatHeader';
import { ChatMessages } from './ChatMessages';
import { ChatInput } from './ChatInput';

export function ChatContainer() {
  return (
    <div className="flex flex-col h-full bg-white dark:bg-black">
      <ChatHeader />
      <ChatMessages />
      <ChatInput />
    </div>
  );
}