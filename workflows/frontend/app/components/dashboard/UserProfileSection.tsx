import { useAuthInfo } from '@propelauth/react';
import { LogOut, MoreHorizontal, ChevronUp, User2 } from 'lucide-react';
import React, { useState } from 'react';

interface UserProfileProps {
  onSignOut: () => void;
  onAccountsClick: () => void;
}

const UserProfileSection = ({ onSignOut, onAccountsClick }: UserProfileProps) => {
  const [isOpen, setIsOpen] = useState(false);
  const { userClass } = useAuthInfo();
  const firstName = userClass?.firstName ?? '';
  const lastName = userClass?.lastName ?? '';
  const fullName = `${firstName} ${lastName}`;
  const pictureUrl = userClass?.pictureUrl;
  return (
    <div className="relative">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="w-full flex items-center justify-between h-[36px] px-2 rounded-lg hover:bg-hover transition-colors duration-200"
      >
        <div className="flex items-center space-x-3">
          <div className="w-4 h-4 rounded-full bg-theme-purple-500 flex items-center justify-center text-white font-semibold text-lg">
            {pictureUrl ? (
              <img
                src={pictureUrl}
                alt="User"
                className="w-full h-full object-cover rounded-full"
              />
            ) : (
              <User2 className="w-6 h-6" />
            )}
          </div>
          {fullName && (
            <span className="text-primary text-[13px] whitespace-nowrap">{fullName}</span>
          )}
        </div>
        {isOpen ? (
          <ChevronUp className="w-3 h-3 text-secondary" />
        ) : (
          <MoreHorizontal className="w-3 h-3 text-secondary" />
        )}
      </button>

      {isOpen && (
        <div className="absolute bottom-full border border-border bg-background-secondary left-0 w-full mb-2 rounded-lg shadow-lg overflow-hidden">
          <button
            onClick={onAccountsClick}
            className="w-full flex items-center justify-between h-[36px] px-2 text-[13px] hover:bg-hover transition-colors duration-200"
          >
            <div className="flex items-center space-x-3">
              <User2 className="w-4 h-4 text-secondary" />
              <span className="text-primary whitespace-nowrap">Accounts</span>
            </div>
          </button>
          <button
            onClick={onSignOut}
            className="w-full flex items-center justify-between h-[36px] px-2 text-[13px] hover:bg-hover transition-colors duration-200"
          >
            <div className="flex items-center space-x-3">
              <LogOut className="w-4 h-4 text-secondary" />
              <span className="text-primary whitespace-nowrap">Sign out</span>
            </div>
          </button>
        </div>
      )}
    </div>
  );
};

export default UserProfileSection;
