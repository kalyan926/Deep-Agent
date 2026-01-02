import React, { useState } from 'react';
import './FileSystemViewer.css';

interface FileNode {
  name: string;
  type: 'file' | 'directory';
  path: string;
  content?: string;
  children?: FileNode[];
}

interface FileSystemViewerProps {
  filesystem: Record<string, string>;
  onFileClick: (path: string, content: string) => void;
}

const FileSystemViewer: React.FC<FileSystemViewerProps> = ({ filesystem, onFileClick }) => {
  const [expandedDirs, setExpandedDirs] = useState<Set<string>>(new Set(['/']));

  // Build tree structure from flat filesystem
  const buildFileTree = (): FileNode[] => {
    const root: FileNode = {
      name: '/',
      type: 'directory',
      path: '/',
      children: [],
    };

    const pathMap = new Map<string, FileNode>();
    pathMap.set('/', root);

    // Sort paths to ensure parent directories come before children
    const sortedPaths = Object.keys(filesystem).sort();

    for (const path of sortedPaths) {
      const parts = path.split('/').filter(Boolean);
      let currentPath = '';

      for (let i = 0; i < parts.length; i++) {
        const part = parts[i];
        const parentPath = currentPath || '/';
        currentPath = currentPath + '/' + part;

        if (!pathMap.has(currentPath)) {
          const isFile = i === parts.length - 1;
          const node: FileNode = {
            name: part,
            type: isFile ? 'file' : 'directory',
            path: currentPath,
            content: isFile ? filesystem[path] : undefined,
            children: isFile ? undefined : [],
          };

          pathMap.set(currentPath, node);

          const parent = pathMap.get(parentPath);
          if (parent && parent.children) {
            parent.children.push(node);
          }
        }
      }
    }

    return root.children || [];
  };

  const toggleDirectory = (path: string) => {
    setExpandedDirs((prev) => {
      const newSet = new Set(prev);
      if (newSet.has(path)) {
        newSet.delete(path);
      } else {
        newSet.add(path);
      }
      return newSet;
    });
  };

  const renderNode = (node: FileNode, depth: number = 0): React.ReactNode => {
    const isExpanded = expandedDirs.has(node.path);
    const hasChildren = node.children && node.children.length > 0;

    if (node.type === 'directory') {
      return (
        <div key={node.path} className="fs-node">
          <div
            className="fs-directory"
            style={{ paddingLeft: `${depth * 16}px` }}
            onClick={() => toggleDirectory(node.path)}
          >
            <svg
              className={`fs-arrow ${isExpanded ? 'expanded' : ''}`}
              width="12"
              height="12"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <polyline points="9 18 15 12 9 6"></polyline>
            </svg>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path>
            </svg>
            <span className="fs-name">{node.name}</span>
          </div>
          {isExpanded && hasChildren && (
            <div className="fs-children">
              {node.children!.map((child) => renderNode(child, depth + 1))}
            </div>
          )}
        </div>
      );
    } else {
      return (
        <div
          key={node.path}
          className="fs-file"
          style={{ paddingLeft: `${(depth + 1) * 16}px` }}
          onClick={() => onFileClick(node.path, node.content || '')}
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M13 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"></path>
            <polyline points="13 2 13 9 20 9"></polyline>
          </svg>
          <span className="fs-name">{node.name}</span>
        </div>
      );
    }
  };

  const fileTree = buildFileTree();

  if (Object.keys(filesystem).length === 0) {
    return (
      <div className="fs-empty">
        <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
          <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path>
        </svg>
        <p>No files in filesystem</p>
      </div>
    );
  }

  return (
    <div className="fs-tree">
      <div className="fs-root">
        <div
          className="fs-directory fs-root-dir"
          onClick={() => toggleDirectory('/')}
        >
          <svg
            className={`fs-arrow ${expandedDirs.has('/') ? 'expanded' : ''}`}
            width="12"
            height="12"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <polyline points="9 18 15 12 9 6"></polyline>
          </svg>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"></path>
          </svg>
          <span className="fs-name">Root</span>
        </div>
        {expandedDirs.has('/') && (
          <div className="fs-children">
            {fileTree.map((node) => renderNode(node, 0))}
          </div>
        )}
      </div>
    </div>
  );
};

export default FileSystemViewer;
