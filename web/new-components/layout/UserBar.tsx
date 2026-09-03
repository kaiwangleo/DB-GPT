import UserMenu from './UserMenu';

function UserBar({ onlyAvatar = false }) {
  return <UserMenu variant={onlyAvatar ? 'avatar' : 'sidebar'} />;
}

export default UserBar;
